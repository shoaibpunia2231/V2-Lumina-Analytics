"""
Phase 8: Time-Series Forecasting Engine Orchestrator

Integrates Lakehouse Parquet loading, chronological zero-leakage preprocessing,
model fitting (Baseline, Statistical, ML), chronological validation & test evaluation,
prediction intervals, Parquet & DB persistence, and background execution.
"""
import io
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import public_error
from app.core.logging import logger
from app.db.base import utc_now
from app.db.models.dataset import Dataset
from app.db.models.forecast import (
    ForecastAlgorithm,
    ForecastFrequency,
    ForecastResultRecord,
    ForecastRun,
    ForecastRunStatus,
)
from app.db.models.user import User
from app.db.session import SessionLocal
from app.services.audit_service import log_audit_event
from app.services.forecasting.baseline import (
    MovingAverageForecaster,
    NaiveForecaster,
    SeasonalNaiveForecaster,
)
from app.services.forecasting.evaluator import (
    compute_forecast_metrics,
    compute_prediction_intervals,
)
from app.services.forecasting.ml_forecaster import MLTimeSeriesForecaster
from app.services.forecasting.preprocessor import (
    chronological_split,
    prepare_time_series,
)
from app.services.forecasting.statistical import (
    ARIMAForecaster,
    ExponentialSmoothingForecaster,
)
from app.services.forecasting.validator import (
    ForecastValidationError,
    validate_forecasting_request,
)
from app.services.profiling_service import _get_silver_parquet_path, _load_dataframe
from app.services.storage import get_storage_service


def _instantiate_forecaster(
    algorithm: str,
    configuration: Dict[str, Any],
    frequency: str = "D",
) -> Any:
    """Instantiates the appropriate model class based on algorithm name."""
    algo = algorithm.lower().strip()
    sp = configuration.get("seasonal_period", 7 if frequency in ("D", "H") else 12)

    if algo == ForecastAlgorithm.NAIVE:
        return NaiveForecaster()
    elif algo == ForecastAlgorithm.SEASONAL_NAIVE:
        return SeasonalNaiveForecaster(seasonal_period=sp)
    elif algo == ForecastAlgorithm.MOVING_AVERAGE:
        return MovingAverageForecaster(window_size=configuration.get("window_size", 7))
    elif algo == ForecastAlgorithm.EXPONENTIAL_SMOOTHING:
        return ExponentialSmoothingForecaster(trend="add", seasonal=None)
    elif algo == ForecastAlgorithm.HOLT_WINTERS:
        return ExponentialSmoothingForecaster(trend="add", seasonal="add", seasonal_periods=sp)
    elif algo == ForecastAlgorithm.ARIMA:
        order = configuration.get("order", (1, 1, 1))
        return ARIMAForecaster(order=tuple(order))
    elif algo == ForecastAlgorithm.SARIMA:
        order = configuration.get("order", (1, 1, 1))
        seasonal_order = configuration.get("seasonal_order", (1, 0, 1, sp))
        return ARIMAForecaster(order=tuple(order), seasonal_order=tuple(seasonal_order))
    elif algo in (ForecastAlgorithm.RANDOM_FOREST, ForecastAlgorithm.GRADIENT_BOOSTING):
        return MLTimeSeriesForecaster(
            algorithm=algo,
            n_lags=configuration.get("n_lags", 7),
            rolling_window=configuration.get("rolling_window", 7),
            random_state=configuration.get("random_seed", 42),
        )
    else:
        # Default fallback
        return NaiveForecaster()


def execute_forecasting(
    db: Session,
    run: ForecastRun,
    dataset: Dataset,
    user_id: Optional[uuid.UUID] = None,
) -> ForecastRun:
    """
    Executes synchronous or background forecasting pipeline.
    """
    start_time = time.time()
    run.status = ForecastRunStatus.RUNNING
    run.started_at = utc_now()
    run.progress = 0.10
    db.commit()

    try:
        # 1. Load Dataset from Lakehouse Silver Parquet
        parquet_path = _get_silver_parquet_path(dataset)
        if not parquet_path:
            raise ForecastValidationError(f"Dataset '{dataset.id}' has no processed Silver Parquet artifact.")

        df, is_sampled, _ = _load_dataframe(parquet_path)
        if df.empty:
            raise ForecastValidationError("Dataset contains zero records.")

        run.progress = 0.20
        db.commit()

        # 2. Validate forecasting request
        val_res = validate_forecasting_request(
            df=df,
            timestamp_column=run.timestamp_column,
            target_column=run.target_column,
            algorithm=run.algorithm,
            frequency=run.frequency,
            forecast_horizon=run.forecast_horizon,
            explanatory_columns=run.explanatory_columns,
            configuration=run.configuration,
        )
        if not val_res["is_valid"]:
            raise ForecastValidationError(
                f"Validation failed: {', '.join(val_res['errors'])}",
                errors=val_res["errors"],
            )

        run.timestamp_column = val_res["timestamp_column"]
        run.target_column = val_res["target_column"]
        run.frequency = val_res["frequency"]
        run.forecast_horizon = val_res["forecast_horizon"]
        run.explanatory_columns = val_res["explanatory_columns"]
        run.configuration = val_res["configuration"]

        run.progress = 0.35
        db.commit()

        # 3. Clean, Resample and Chronologically Order Time-Series
        ts_df, transform_log, preproc_warnings = prepare_time_series(
            df=df,
            timestamp_column=run.timestamp_column,
            target_column=run.target_column,
            frequency=run.frequency,
            aggregation_policy=run.configuration.get("aggregation_policy", "mean"),
            missing_value_policy=run.configuration.get("missing_value_policy", "interpolate"),
            explanatory_columns=run.explanatory_columns,
        )

        total_ts_len = len(ts_df)
        if total_ts_len < 5:
            raise ForecastValidationError(
                f"After resampling, only {total_ts_len} time points remain. Forecasting requires at least 5 points."
            )

        run.progress = 0.50
        db.commit()

        # 4. Chronological Train / Validation / Test Separation
        train_df, val_df, test_df = chronological_split(
            ts_df,
            forecast_horizon=run.forecast_horizon,
        )

        # 5. Fit model on train and evaluate on validation set
        val_horizon = len(val_df)
        forecaster_val = _instantiate_forecaster(run.algorithm, run.configuration, run.frequency)

        # Handle fit method differences
        if isinstance(forecaster_val, MLTimeSeriesForecaster):
            forecaster_val.fit(train_df[run.target_column], frequency=run.frequency)
            val_preds = forecaster_val.predict(val_horizon)
        elif isinstance(forecaster_val, ARIMAForecaster):
            forecaster_val.fit(train_df[run.target_column])
            val_preds, _ = forecaster_val.predict(val_horizon)
        else:
            forecaster_val.fit(train_df[run.target_column])
            val_preds = forecaster_val.predict(val_horizon)

        val_metrics = compute_forecast_metrics(val_df[run.target_column].to_numpy(), val_preds)

        # Baseline comparison (Naive model on validation)
        naive_baseline = NaiveForecaster().fit(train_df[run.target_column])
        naive_val_preds = naive_baseline.predict(val_horizon)
        baseline_metrics = compute_forecast_metrics(val_df[run.target_column].to_numpy(), naive_val_preds)

        run.progress = 0.70
        db.commit()

        # 6. Fit model on Train + Val and evaluate on held-out Test set
        train_val_df = pd.concat([train_df, val_df])
        test_horizon = len(test_df)
        forecaster_test = _instantiate_forecaster(run.algorithm, run.configuration, run.frequency)

        if isinstance(forecaster_test, MLTimeSeriesForecaster):
            forecaster_test.fit(train_val_df[run.target_column], frequency=run.frequency)
            test_preds = forecaster_test.predict(test_horizon)
        elif isinstance(forecaster_test, ARIMAForecaster):
            forecaster_test.fit(train_val_df[run.target_column])
            test_preds, _ = forecaster_test.predict(test_horizon)
        else:
            forecaster_test.fit(train_val_df[run.target_column])
            test_preds = forecaster_test.predict(test_horizon)

        test_metrics = compute_forecast_metrics(test_df[run.target_column].to_numpy(), test_preds)

        run.progress = 0.80
        db.commit()

        # 7. Final Model Fitting on All Data and Future Horizon Forecast
        final_forecaster = _instantiate_forecaster(run.algorithm, run.configuration, run.frequency)
        native_intervals = None

        if isinstance(final_forecaster, MLTimeSeriesForecaster):
            final_forecaster.fit(ts_df[run.target_column], frequency=run.frequency)
            future_preds = final_forecaster.predict(run.forecast_horizon)
            residual_std = final_forecaster.residual_std
        elif isinstance(final_forecaster, ARIMAForecaster):
            final_forecaster.fit(ts_df[run.target_column])
            future_preds, native_intervals = final_forecaster.predict(run.forecast_horizon)
            residual_std = final_forecaster.residual_std
        else:
            final_forecaster.fit(ts_df[run.target_column])
            future_preds = final_forecaster.predict(run.forecast_horizon)
            residual_std = final_forecaster.residual_std

        # Compute prediction intervals
        if native_intervals is not None:
            lower_bound, upper_bound = native_intervals
        else:
            lower_bound, upper_bound = compute_prediction_intervals(
                y_pred=future_preds,
                residual_std=residual_std,
                confidence_level=run.configuration.get("confidence_level", 0.95),
                non_negative=bool(np.all(ts_df[run.target_column].to_numpy() >= 0)),
            )

        # Generate future timestamps
        last_dt = ts_df.index[-1]
        freq_alias_map = {"H": "h", "D": "D", "W": "W", "M": "ME", "Q": "QE"}
        p_freq = freq_alias_map.get(run.frequency.upper(), run.frequency)
        future_dates = pd.date_range(
            start=last_dt,
            periods=run.forecast_horizon + 1,
            freq=p_freq,
        )[1:]

        run.progress = 0.90
        db.commit()

        # 8. Build Records for Relational Persistence and Lakehouse Parquet
        records_to_insert: List[ForecastResultRecord] = []
        parquet_rows: List[Dict[str, Any]] = []

        # A. Historical training/validation points (up to last 100 historical points for charting)
        hist_sample = ts_df.tail(100)
        for ts, row in hist_sample.iterrows():
            actual = float(row[run.target_column])
            rec = ForecastResultRecord(
                workspace_id=run.workspace_id,
                run_id=run.id,
                timestamp=ts.to_pydatetime() if hasattr(ts, "to_pydatetime") else ts,
                actual_value=actual,
                predicted_value=actual,
                lower_bound=None,
                upper_bound=None,
                point_type="historical",
            )
            records_to_insert.append(rec)
            parquet_rows.append({
                "timestamp": ts.isoformat(),
                "actual_value": actual,
                "predicted_value": actual,
                "lower_bound": None,
                "upper_bound": None,
                "point_type": "historical",
            })

        # B. Future forecast points
        for i in range(run.forecast_horizon):
            f_dt = future_dates[i]
            p_val = float(future_preds[i])
            lb_val = float(lower_bound[i]) if lower_bound is not None else None
            ub_val = float(upper_bound[i]) if upper_bound is not None else None

            rec = ForecastResultRecord(
                workspace_id=run.workspace_id,
                run_id=run.id,
                timestamp=f_dt.to_pydatetime() if hasattr(f_dt, "to_pydatetime") else f_dt,
                actual_value=None,
                predicted_value=p_val,
                lower_bound=lb_val,
                upper_bound=ub_val,
                point_type="forecast",
            )
            records_to_insert.append(rec)
            parquet_rows.append({
                "timestamp": f_dt.isoformat(),
                "actual_value": None,
                "predicted_value": p_val,
                "lower_bound": lb_val,
                "upper_bound": ub_val,
                "point_type": "forecast",
            })

        db.add_all(records_to_insert)

        # Save Parquet artifact in Lakehouse storage
        storage = get_storage_service()
        storage_key = (
            f"workspaces/{run.workspace_id}/datasets/{dataset.id}/forecast_runs/{run.id}/forecast.parquet"
        )
        res_df = pd.DataFrame(parquet_rows)
        p_buf = io.BytesIO()
        res_df.to_parquet(p_buf, engine="pyarrow", index=False)
        storage.save_bytes(p_buf.getvalue(), storage_key)
        run.artifact_storage_key = storage_key

        # 9. Update Run Metadata & Status
        run.evaluation_metrics = {
            "validation": val_metrics,
            "test": test_metrics,
            "baseline": baseline_metrics,
        }

        model_meta = {
            "transform_log": transform_log,
            "residual_std": round(residual_std, 4),
            "warnings": preproc_warnings + val_res.get("warnings", []) + test_metrics.get("warnings", []),
        }
        if hasattr(final_forecaster, "feature_importance") and final_forecaster.feature_importance:
            model_meta["feature_importance"] = final_forecaster.feature_importance
        if hasattr(final_forecaster, "model_info") and final_forecaster.model_info:
            model_meta["statistical_info"] = final_forecaster.model_info

        run.model_metadata = model_meta
        run.status = ForecastRunStatus.COMPLETED
        run.progress = 1.0
        run.completed_at = utc_now()
        db.commit()
        db.refresh(run)

        # 10. Audit Event Logging
        log_audit_event(
            db=db,
            workspace_id=run.workspace_id,
            actor_id=user_id,
            action="forecasting.run.completed",
            resource_type="forecast_run",
            resource_id=str(run.id),
            metadata={
                "dataset_id": str(dataset.id),
                "algorithm": run.algorithm,
                "target_column": run.target_column,
                "horizon": run.forecast_horizon,
                "test_rmse": test_metrics.get("rmse"),
                "duration_seconds": round(time.time() - start_time, 2),
            },
        )

        return run

    except Exception as exc:
        db.rollback()
        logger.error("Forecasting failed for run %s: %s", run.id, exc, exc_info=True)
        run.status = ForecastRunStatus.FAILED
        run.completed_at = utc_now()
        run.error_summary = public_error(exc)
        db.commit()

        log_audit_event(
            db=db,
            workspace_id=run.workspace_id,
            actor_id=user_id,
            action="forecasting.run.failed",
            resource_type="forecast_run",
            resource_id=str(run.id),
            metadata={"error": public_error(exc)},
        )
        raise exc


def launch_forecasting_async(
    run_id: uuid.UUID,
    dataset_id: uuid.UUID,
    user_id: Optional[uuid.UUID] = None,
) -> None:
    """
    Background worker task for asynchronous time-series forecasting.
    """
    db = SessionLocal()
    try:
        run = db.query(ForecastRun).filter(ForecastRun.id == run_id).first()
        dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not run or not dataset:
            logger.error("Async forecast worker: Run or Dataset not found.")
            return

        execute_forecasting(
            db=db,
            run=run,
            dataset=dataset,
            user_id=user_id,
        )
    except Exception as e:
        logger.error("Async forecast worker exception for run %s: %s", run_id, e)
    finally:
        db.close()

"""
Phase 7: AutoML Training Engine Orchestrator

Integrates Lakehouse Parquet loading, zero-leakage scikit-learn pipelines,
cross-validation, optional hyperparameter tuning, model ranking,
holdout test evaluation, artifact persistence, and database tracking.
"""
import asyncio
import io
import os
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import KFold, StratifiedKFold, cross_validate, train_test_split, GridSearchCV
from sklearn.pipeline import Pipeline
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import public_error
from app.core.logging import logger
from app.db.base import utc_now
from app.db.models.dataset import Dataset, DatasetStatus
from app.db.models.ml import (
    EvaluationType,
    ModelEvaluation,
    ModelTrainingRun,
    TaskType,
    TrainedModel,
    TrainedModelStatus,
    TrainingRunStatus,
)
from app.db.models.user import User
from app.db.session import SessionLocal
from app.services.audit_service import log_audit_event
from app.services.ml.algorithms import (
    SUPPORTED_CLASSIFIERS,
    SUPPORTED_REGRESSORS,
    instantiate_estimator,
)
from app.services.ml.evaluator import evaluate_classifier, evaluate_regressor
from app.services.ml.explainer import compute_feature_importance
from app.services.ml.preprocessor import (
    build_preprocessing_pipeline,
    extract_transformed_feature_names,
)
from app.services.ml.validator import MLValidationError, validate_ml_training_request
from app.services.profiling_service import _get_silver_parquet_path, _load_dataframe
from app.services.storage import get_storage_service


def _get_scoring_metric(task_type: str, user_metric: Optional[str] = None, n_classes: int = 2) -> str:
    """Resolves standard scikit-learn scoring string for model evaluation."""
    if task_type == TaskType.CLASSIFICATION:
        if user_metric and user_metric.lower() in ("accuracy", "f1_macro", "f1_weighted", "roc_auc"):
            metric = user_metric.lower()
            return "roc_auc_ovr" if metric == "roc_auc" and n_classes > 2 else metric
        return "accuracy"
    else:
        short_names = {
            "rmse": "neg_root_mean_squared_error",
            "mse": "neg_mean_squared_error",
            "mae": "neg_mean_absolute_error",
        }
        user_metric = short_names.get((user_metric or "").lower(), user_metric)
        if user_metric and user_metric.lower() in ("r2", "neg_mean_squared_error", "neg_root_mean_squared_error", "neg_mean_absolute_error"):
            return user_metric.lower()
        return "r2"


def execute_automl_training(
    db: Session,
    training_run: ModelTrainingRun,
    dataset: Dataset,
    user_id: Optional[uuid.UUID] = None,
) -> ModelTrainingRun:
    """
    Executes synchronous or background AutoML training pipeline.
    """
    start_time = time.time()
    training_run.status = TrainingRunStatus.RUNNING
    training_run.started_at = utc_now()
    training_run.progress = 0.05
    db.commit()

    try:
        # 1. Load Dataset from Lakehouse Silver Parquet
        parquet_path = _get_silver_parquet_path(dataset)
        if not parquet_path:
            raise MLValidationError(f"Dataset '{dataset.id}' has no processed Silver Parquet artifact.")

        df, is_sampled, sample_size = _load_dataframe(parquet_path)
        if df.empty:
            raise MLValidationError("Dataset contains zero records.")

        # Downsample if exceedingly large to respect resource limits
        if len(df) > settings.ML_MAX_SAMPLE_ROWS:
            df = df.sample(n=settings.ML_MAX_SAMPLE_ROWS, random_state=42)
            logger.info(
                "AutoML: sampled %d rows from dataset %s for training.",
                settings.ML_MAX_SAMPLE_ROWS, dataset.id,
            )

        # 2. Extract Configurations
        target_col = training_run.target_column
        feature_cfg = training_run.feature_configuration or {}
        split_cfg = training_run.split_configuration or {}
        eval_cfg = training_run.evaluation_configuration or {}

        inc_features = feature_cfg.get("included_features")
        exc_features = feature_cfg.get("excluded_features")
        test_size = float(split_cfg.get("test_size", 0.2))
        random_seed = int(split_cfg.get("random_seed", 42))
        cv_folds = min(int(eval_cfg.get("cv_folds", settings.ML_DEFAULT_CV_FOLDS)), settings.ML_MAX_CV_FOLDS)
        enable_tuning = bool(eval_cfg.get("enable_tuning", False))
        user_metric = eval_cfg.get("primary_metric")
        selected_algos = eval_cfg.get("algorithms")

        # 3. Validate Training Request
        val_res = validate_ml_training_request(
            df=df,
            target_column=target_col,
            task_type=training_run.task_type,
            included_features=inc_features,
            excluded_features=exc_features,
            test_size=test_size,
            cv_folds=cv_folds,
        )

        if not val_res["is_valid"]:
            raise MLValidationError("Dataset validation failed.", errors=val_res["errors"])

        training_run.progress = 0.15
        db.commit()

        # 4. Prepare Target and Clean Data
        features = val_res["validated_features"]
        clean_df = df.dropna(subset=[target_col])
        X = clean_df[features].copy()
        y = clean_df[target_col].copy()

        # Categorize feature types for ColumnTransformer
        numeric_cols = [c for c in features if pd.api.types.is_numeric_dtype(X[c]) and not pd.api.types.is_bool_dtype(X[c])]
        categorical_cols = [c for c in features if c not in numeric_cols]

        task_type = val_res["resolved_task_type"]
        scoring_metric = _get_scoring_metric(task_type, user_metric, int(y.nunique()))

        # 5. Data Splitting (zero test-set leakage)
        stratify_y = None
        if task_type == TaskType.CLASSIFICATION:
            class_counts = y.value_counts()
            if (class_counts >= 2).all() and len(class_counts) > 1:
                stratify_y = y

        X_train, X_test, y_train, y_test = train_test_split(
            X,
            y,
            test_size=test_size,
            random_state=random_seed,
            stratify=stratify_y,
        )

        training_run.progress = 0.25
        db.commit()

        # 6. Resolve Candidate Algorithms
        available_registry = SUPPORTED_CLASSIFIERS if task_type == TaskType.CLASSIFICATION else SUPPORTED_REGRESSORS
        if selected_algos and isinstance(selected_algos, list):
            algorithms_to_train = [a for a in selected_algos if a in available_registry]
        else:
            algorithms_to_train = list(available_registry.keys())

        if not algorithms_to_train:
            algorithms_to_train = list(available_registry.keys())

        # Bound candidates to limit duration
        algorithms_to_train = algorithms_to_train[:settings.ML_MAX_MODELS_PER_RUN]

        # 7. Cross-Validation & Candidate Fitting
        cv_splitter = (
            StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=random_seed)
            if task_type == TaskType.CLASSIFICATION
            else KFold(n_splits=cv_folds, shuffle=True, random_state=random_seed)
        )

        candidate_results: List[Dict[str, Any]] = []
        progress_per_algo = 0.60 / max(len(algorithms_to_train), 1)
        storage_service = get_storage_service()

        for idx, algo_key in enumerate(algorithms_to_train):
            algo_start = time.time()
            algo_meta = available_registry[algo_key]
            model_inst = instantiate_estimator(algo_key, task_type, random_state=random_seed)

            preprocessor = build_preprocessing_pipeline(numeric_cols, categorical_cols)
            pipeline = Pipeline(steps=[("preprocessor", preprocessor), ("model", model_inst)])

            # Cross-validation
            try:
                # Folds are independent, so running them side by side gives the same scores. Threads
                # share the data; half of the processors stay free for other requests.
                with joblib.parallel_backend("threading"):
                    cv_res = cross_validate(
                        pipeline,
                        X_train,
                        y_train,
                        cv=cv_splitter,
                        scoring=scoring_metric,
                        return_train_score=False,
                        n_jobs=min(cv_folds, max(1, (os.cpu_count() or 1) // 2)),
                    )
                test_scores = cv_res["test_score"]
                mean_cv = float(np.mean(test_scores))
                std_cv = float(np.std(test_scores))
                if not np.isfinite(mean_cv):
                    raise ValueError("At least one cross-validation fold produced no score.")
                cv_metrics = {
                    "metric": scoring_metric,
                    "mean_score": round(mean_cv, 4),
                    "std_score": round(std_cv, 4),
                    "fold_scores": [round(float(s), 4) for s in test_scores],
                }
            except Exception as cv_err:
                logger.warning("CV failed for %s: %s", algo_key, cv_err)
                cv_metrics = {
                    "metric": scoring_metric,
                    "mean_score": None,
                    "std_score": None,
                    "error": public_error(cv_err),
                }
                mean_cv = None

            # Optional bounded hyperparameter tuning
            best_params = {}
            if enable_tuning and algo_meta.get("param_grid"):
                try:
                    grid = GridSearchCV(
                        pipeline,
                        param_grid=algo_meta["param_grid"],
                        cv=3,
                        scoring=scoring_metric,
                        n_jobs=1,
                    )
                    grid.fit(X_train, y_train)
                    pipeline = grid.best_estimator_
                    best_params = {str(k): str(v) for k, v in grid.best_params_.items()}
                    # Rank the tuned model by its own cross-validation result.
                    if np.isfinite(grid.best_score_):
                        mean_cv = float(grid.best_score_)
                        cv_metrics = {
                            "metric": scoring_metric,
                            "mean_score": round(mean_cv, 4),
                            "std_score": round(float(grid.cv_results_["std_test_score"][grid.best_index_]), 4),
                            "folds": 3,
                            "tuned": True,
                        }
                except Exception as tune_err:
                    logger.warning("Tuning failed for %s: %s", algo_key, tune_err)
                    pipeline.fit(X_train, y_train)
            else:
                # Fit pipeline on full training split
                pipeline.fit(X_train, y_train)

            # Extract transformed feature names from fitted preprocessor
            fitted_preprocessor = pipeline.named_steps["preprocessor"]
            transformed_names = extract_transformed_feature_names(
                fitted_preprocessor, numeric_cols, categorical_cols
            )

            # Held-out Test Set Evaluation
            y_pred = pipeline.predict(X_test)
            y_prob = None
            if task_type == TaskType.CLASSIFICATION and hasattr(pipeline, "predict_proba"):
                try:
                    y_prob = pipeline.predict_proba(X_test)
                except Exception:
                    pass

            if task_type == TaskType.CLASSIFICATION:
                classes = getattr(pipeline.named_steps["model"], "classes_", None)
                test_metrics, diag_data, test_warnings = evaluate_classifier(
                    y_true=y_test.to_numpy(),
                    y_pred=y_pred,
                    y_prob=y_prob,
                    classes=classes,
                )
            else:
                test_metrics, diag_data, test_warnings = evaluate_regressor(
                    y_true=y_test.to_numpy(),
                    y_pred=y_pred,
                )

            # Feature Importance
            feat_imp, imp_method, imp_warnings = compute_feature_importance(
                fitted_pipeline=pipeline,
                original_features=features,
                transformed_feature_names=transformed_names,
                X_val=X_test,
                y_val=y_test.to_numpy(),
            )
            all_warnings = test_warnings + imp_warnings

            algo_duration = round(time.time() - algo_start, 3)

            # Serialize pipeline artifact to bytes
            buffer = io.BytesIO()
            joblib.dump(pipeline, buffer)
            model_bytes = buffer.getvalue()

            model_id = uuid.uuid4()
            storage_key = f"workspaces/{training_run.workspace_id}/models/{model_id}/model.joblib"
            size_bytes, checksum = storage_service.save_bytes(model_bytes, storage_key)

            candidate_results.append({
                "model_id": model_id,
                "model_name": algo_meta["display_name"],
                "algorithm": algo_key,
                "pipeline": pipeline,
                "cv_score": mean_cv,
                "validation_metrics": cv_metrics,
                "test_metrics": test_metrics,
                "diagnostic_data": diag_data,
                "feature_importance": feat_imp,
                "warnings": all_warnings,
                "selected_params": best_params or getattr(model_inst, "get_params", lambda: {})(),
                "storage_key": storage_key,
                "size_bytes": size_bytes,
                "checksum": checksum,
                "duration": algo_duration,
                "preprocessing_config": {
                    "numeric_features": numeric_cols,
                    "categorical_features": categorical_cols,
                    "transformed_feature_count": len(transformed_names),
                },
            })

            training_run.progress = round(0.25 + (idx + 1) * progress_per_algo, 2)
            db.commit()

        # 8. Rank Candidates and Select Best Model
        if not candidate_results:
            raise MLValidationError("All candidate algorithm training attempts failed.")

        # Sort by CV score descending. Models without a valid score come last and cannot be recommended.
        candidate_results.sort(key=lambda x: (x["cv_score"] is not None, x["cv_score"] or 0.0), reverse=True)
        if candidate_results[0]["cv_score"] is None:
            raise MLValidationError("Cross-validation failed for every candidate algorithm.")
        recommended_model_id = candidate_results[0]["model_id"]

        # 9. Persist Models and Evaluation Records
        for candidate in candidate_results:
            is_rec = candidate["model_id"] == recommended_model_id
            trained_model = TrainedModel(
                id=candidate["model_id"],
                workspace_id=training_run.workspace_id,
                training_run_id=training_run.id,
                dataset_id=dataset.id,
                model_name=candidate["model_name"],
                algorithm=candidate["algorithm"],
                task_type=task_type,
                target_column=target_col,
                version=1,
                is_recommended=is_rec,
                artifact_storage_key=candidate["storage_key"],
                artifact_size_bytes=candidate["size_bytes"],
                artifact_checksum_sha256=candidate["checksum"],
                preprocessing_configuration=candidate["preprocessing_config"],
                selected_parameters={str(k): str(v) for k, v in candidate["selected_params"].items()},
                validation_metrics=candidate["validation_metrics"],
                test_metrics=candidate["test_metrics"],
                feature_importance=candidate["feature_importance"],
                training_duration_seconds=candidate["duration"],
                status=TrainedModelStatus.READY,
                created_by_id=user_id,
            )
            db.add(trained_model)

            # Add Evaluation record
            evaluation = ModelEvaluation(
                workspace_id=training_run.workspace_id,
                model_id=candidate["model_id"],
                dataset_id=dataset.id,
                evaluation_type=EvaluationType.HOLDOUT_TEST,
                metrics=candidate["test_metrics"],
                diagnostic_data=candidate["diagnostic_data"],
                warnings=candidate["warnings"],
                created_by_id=user_id,
            )
            db.add(evaluation)

        # 10. Finalize Training Run
        training_run.status = TrainingRunStatus.COMPLETED
        training_run.progress = 1.0
        training_run.completed_at = utc_now()
        training_run.error_summary = None
        db.commit()

        # Log Audit Event
        log_audit_event(
            db=db,
            workspace_id=training_run.workspace_id,
            actor_id=user_id,
            action="ml.train.completed",
            resource_type="ml_training_run",
            resource_id=str(training_run.id),
            metadata={
                "dataset_id": str(dataset.id),
                "task_type": task_type,
                "target_column": target_col,
                "models_trained": len(candidate_results),
                "recommended_algorithm": candidate_results[0]["algorithm"],
                "duration_seconds": round(time.time() - start_time, 2),
            },
        )

        try:
            from app.db.models.notification import NotificationSeverity, NotificationType
            from app.services.notification_service import NotificationService

            NotificationService.create_notification(
                db=db,
                workspace_id=training_run.workspace_id,
                user_id=user_id,
                notification_type=NotificationType.MODEL_TRAINING_COMPLETED,
                title=f"AutoML Training Complete ({candidate_results[0]['algorithm']})",
                message=f"Trained {len(candidate_results)} models targeting '{target_col}'.",
                severity=NotificationSeverity.SUCCESS,
                link_url="/dashboard/machine-learning",
                metadata={"training_run_id": str(training_run.id), "dataset_id": str(dataset.id)},
            )
        except Exception:
            pass

        return training_run

    except Exception as exc:
        db.rollback()
        logger.error("AutoML training failed for run %s: %s", training_run.id, exc, exc_info=True)
        training_run.status = TrainingRunStatus.FAILED
        training_run.completed_at = utc_now()
        training_run.error_summary = public_error(exc)
        db.commit()

        log_audit_event(
            db=db,
            workspace_id=training_run.workspace_id,
            actor_id=user_id,
            action="ml.train.failed",
            resource_type="ml_training_run",
            resource_id=str(training_run.id),
            metadata={"error": public_error(exc)},
        )
        try:
            from app.db.models.notification import NotificationSeverity, NotificationType
            from app.services.notification_service import NotificationService

            NotificationService.create_notification(
                db=db,
                workspace_id=training_run.workspace_id,
                user_id=user_id,
                notification_type=NotificationType.MODEL_TRAINING_FAILED,
                title="AutoML Training Failed",
                message=f"Model training encountered an error ({type(exc).__name__}).",
                severity=NotificationSeverity.ERROR,
                link_url="/dashboard/machine-learning",
                send_email=True,
                email_template="job_failed",
                email_context={"job_type": "AutoML Training", "title": "Model Training Run", "message": f"Training failed ({type(exc).__name__})."},
                metadata={"training_run_id": str(training_run.id)},
            )
        except Exception:
            pass
        raise exc


def launch_automl_training_async(
    training_run_id: uuid.UUID,
    dataset_id: uuid.UUID,
    user_id: Optional[uuid.UUID] = None,
) -> None:
    """
    Background worker task for asynchronous AutoML training.
    """
    db = SessionLocal()
    try:
        run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == training_run_id).first()
        dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not run or not dataset:
            logger.error("Async training worker: Run or Dataset not found.")
            return

        execute_automl_training(
            db=db,
            training_run=run,
            dataset=dataset,
            user_id=user_id,
        )
    except Exception as e:
        logger.error("Async training worker exception for run %s: %s", training_run_id, e)
    finally:
        db.close()

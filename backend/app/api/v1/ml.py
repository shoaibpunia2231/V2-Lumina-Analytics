"""
Phase 7: Machine Learning & AutoML REST API Endpoints

Provides endpoints for schema inspection, configuration validation, model training,
run monitoring, model comparisons, feature importance, and batch inference.
Strictly enforces workspace isolation and capability-based RBAC.
"""
import uuid
from typing import Any, Dict, List, Optional, Tuple
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.errors import public_error
from app.api.deps import get_current_user, get_db
from app.core.logging import logger
from app.core.permissions import WorkspaceCapability, check_workspace_permission
from app.db.base import utc_now
from app.db.models.dataset import Dataset, DatasetStatus
from app.db.models.membership import Membership, MembershipStatus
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
from app.db.models.workspace import Workspace
from app.db.session import get_db
from app.schemas.ml import (
    MLRunResultsResponse,
    MLSchemaResponse,
    MLTrainingRequest,
    MLValidationRequest,
    MLValidationResponse,
    ModelEvaluationResponse,
    ModelPredictionRequest,
    ModelPredictionResponse,
    ModelTrainingRunResponse,
    TrainedModelDetail,
    TrainedModelSummary,
)
from app.services.ml.predictor import PredictionError, predict_with_model
from app.services.ml.task_detector import inspect_dataset_ml_schema
from app.services.ml.trainer import execute_automl_training, launch_automl_training_async
from app.services.ml.validator import MLValidationError, validate_ml_training_request
from app.services.profiling_service import _get_silver_parquet_path, _load_dataframe
from app.services.workspace_service import get_workspace_and_membership_for_user


router = APIRouter(tags=["machine-learning"])


def _get_dataset_and_verify_access(
    dataset_id: uuid.UUID,
    user: User,
    db: Session,
    capability: WorkspaceCapability,
) -> Tuple[Dataset, Membership]:
    """
    Retrieves dataset and verifies user's active workspace membership and capability.
    Returns 404 on missing or cross-tenant datasets to prevent ID probing.
    """
    dataset = db.query(Dataset).filter(
        Dataset.id == dataset_id,
        Dataset.is_deleted.is_(False),
    ).first()

    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found or access denied.",
        )

    res = get_workspace_and_membership_for_user(
        workspace_id=dataset.workspace_id,
        user_id=user.id,
        db=db,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found or access denied.",
        )

    _, membership = res
    check_workspace_permission(membership.role, capability)
    return dataset, membership


def _get_model_and_verify_access(
    model_id: uuid.UUID,
    user: User,
    db: Session,
    capability: WorkspaceCapability,
) -> Tuple[TrainedModel, Membership]:
    """
    Retrieves trained model and verifies user's active workspace membership and capability.
    Returns 404 on cross-tenant access.
    """
    model = db.query(TrainedModel).filter(TrainedModel.id == model_id).first()
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model '{model_id}' not found or access denied.",
        )

    res = get_workspace_and_membership_for_user(
        workspace_id=model.workspace_id,
        user_id=user.id,
        db=db,
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model '{model_id}' not found or access denied.",
        )

    _, membership = res
    check_workspace_permission(membership.role, capability)
    return model, membership


# ─── 1. Dataset ML Schema & Validation ────────────────────────────────────────

@router.get(
    "/datasets/{dataset_id}/ml/schema",
    response_model=MLSchemaResponse,
    summary="Inspect dataset columns, types, and eligible ML targets",
)
def get_dataset_ml_schema(
    dataset_id: uuid.UUID,
    target_column: Optional[str] = Query(None, description="Optional target column to analyze"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset, _ = _get_dataset_and_verify_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.MODEL_VIEW,
    )

    parquet_path = _get_silver_parquet_path(dataset)
    if not parquet_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset has no processed Silver Parquet artifact. Run ingestion or profiling first.",
        )

    df, _, _ = _load_dataframe(parquet_path)
    return inspect_dataset_ml_schema(df, target_column=target_column)


@router.post(
    "/datasets/{dataset_id}/ml/validate",
    response_model=MLValidationResponse,
    summary="Validate proposed ML task, features, and split parameters",
)
def validate_dataset_ml_config(
    dataset_id: uuid.UUID,
    payload: MLValidationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset, _ = _get_dataset_and_verify_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.MODEL_VIEW,
    )

    parquet_path = _get_silver_parquet_path(dataset)
    if not parquet_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset has no processed Silver Parquet artifact.",
        )

    df, _, _ = _load_dataframe(parquet_path)
    res = validate_ml_training_request(
        df=df,
        target_column=payload.target_column,
        task_type=payload.task_type,
        included_features=payload.included_features,
        excluded_features=payload.excluded_features,
        test_size=payload.test_size,
        cv_folds=payload.cv_folds,
    )
    return res


# ─── 2. Training Execution & Runs ─────────────────────────────────────────────

@router.post(
    "/datasets/{dataset_id}/ml/train",
    response_model=ModelTrainingRunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Validate and start AutoML model training run",
)
def start_automl_training(
    dataset_id: uuid.UUID,
    payload: MLTrainingRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset, _ = _get_dataset_and_verify_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.MODEL_TRAIN,
    )

    # Initial rapid check
    parquet_path = _get_silver_parquet_path(dataset)
    if not parquet_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dataset has no processed Silver Parquet artifact for training.",
        )

    run = ModelTrainingRun(
        workspace_id=dataset.workspace_id,
        dataset_id=dataset.id,
        dataset_version=dataset.active_version,
        created_by_id=current_user.id,
        task_type=payload.task_type or TaskType.CLASSIFICATION,
        target_column=payload.target_column,
        feature_configuration={
            "included_features": payload.included_features,
            "excluded_features": payload.excluded_features,
        },
        split_configuration={
            "test_size": payload.test_size,
            "random_seed": payload.random_seed,
        },
        evaluation_configuration={
            "cv_folds": payload.cv_folds,
            "primary_metric": payload.primary_metric,
            "enable_tuning": payload.enable_tuning,
            "algorithms": payload.algorithms,
        },
        status=TrainingRunStatus.QUEUED,
        progress=0.0,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    if payload.run_async:
        background_tasks.add_task(
            launch_automl_training_async,
            training_run_id=run.id,
            dataset_id=dataset.id,
            user_id=current_user.id,
        )
    else:
        try:
            execute_automl_training(
                db=db,
                training_run=run,
                dataset=dataset,
                user_id=current_user.id,
            )
            db.refresh(run)
        except MLValidationError as val_err:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"message": str(val_err), "errors": val_err.errors},
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"AutoML training execution failed: {public_error(exc)}",
            )

    resp = ModelTrainingRunResponse.model_validate(run)
    resp.models_count = len(run.models)
    return resp


@router.get(
    "/datasets/{dataset_id}/ml/runs",
    response_model=List[ModelTrainingRunResponse],
    summary="List training runs for dataset",
)
def list_dataset_ml_runs(
    dataset_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset, _ = _get_dataset_and_verify_access(
        dataset_id=dataset_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.MODEL_VIEW,
    )

    runs = db.query(ModelTrainingRun).filter(
        ModelTrainingRun.dataset_id == dataset.id,
        ModelTrainingRun.workspace_id == dataset.workspace_id,
    ).order_by(ModelTrainingRun.created_at.desc()).all()

    results = []
    for r in runs:
        item = ModelTrainingRunResponse.model_validate(r)
        item.models_count = len(r.models)
        results.append(item)
    return results


@router.get(
    "/ml/runs/{run_id}",
    response_model=ModelTrainingRunResponse,
    summary="Get status of an individual AutoML training run",
)
def get_ml_run_status(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == run_id).first()
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Training run '{run_id}' not found.",
        )

    _, membership = get_workspace_and_membership_for_user(
        workspace_id=run.workspace_id,
        user_id=current_user.id,
        db=db,
    )
    check_workspace_permission(membership.role, WorkspaceCapability.MODEL_VIEW)

    resp = ModelTrainingRunResponse.model_validate(run)
    resp.models_count = len(run.models)
    return resp


@router.get(
    "/ml/runs/{run_id}/results",
    response_model=MLRunResultsResponse,
    summary="Retrieve candidate model comparisons and evaluation metrics",
)
def get_ml_run_results(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == run_id).first()
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Training run '{run_id}' not found.",
        )

    _, membership = get_workspace_and_membership_for_user(
        workspace_id=run.workspace_id,
        user_id=current_user.id,
        db=db,
    )
    check_workspace_permission(membership.role, WorkspaceCapability.MODEL_VIEW)

    models_summary: List[TrainedModelSummary] = []
    recommended_model: Optional[TrainedModelDetail] = None

    for m in run.models:
        val_score = None
        if m.validation_metrics and "mean_score" in m.validation_metrics:
            val_score = m.validation_metrics["mean_score"]

        models_summary.append(
            TrainedModelSummary(
                id=m.id,
                model_name=m.model_name,
                algorithm=m.algorithm,
                task_type=m.task_type,
                target_column=m.target_column,
                version=m.version,
                is_recommended=m.is_recommended,
                status=m.status,
                validation_score=val_score,
                test_metrics=m.test_metrics or {},
                training_duration_seconds=m.training_duration_seconds,
                created_at=m.created_at,
            )
        )

        if m.is_recommended:
            recommended_model = TrainedModelDetail.model_validate(m)

    run_resp = ModelTrainingRunResponse.model_validate(run)
    run_resp.models_count = len(run.models)

    return MLRunResultsResponse(
        run=run_resp,
        models=models_summary,
        recommended_model=recommended_model,
    )


@router.post(
    "/ml/runs/{run_id}/cancel",
    response_model=ModelTrainingRunResponse,
    summary="Cancel a queued or active training run",
)
def cancel_ml_training_run(
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run = db.query(ModelTrainingRun).filter(ModelTrainingRun.id == run_id).first()
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Training run '{run_id}' not found.",
        )

    _, membership = get_workspace_and_membership_for_user(
        workspace_id=run.workspace_id,
        user_id=current_user.id,
        db=db,
    )
    check_workspace_permission(membership.role, WorkspaceCapability.MODEL_TRAIN)

    if run.status in (TrainingRunStatus.COMPLETED, TrainingRunStatus.FAILED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel a run that is already {run.status}.",
        )

    run.status = TrainingRunStatus.CANCELLED
    run.completed_at = utc_now()
    run.error_summary = "Training run cancelled by user."
    db.commit()
    db.refresh(run)

    resp = ModelTrainingRunResponse.model_validate(run)
    resp.models_count = len(run.models)
    return resp


# ─── 3. Trained Models & Serving ──────────────────────────────────────────────

@router.get(
    "/models",
    response_model=List[TrainedModelSummary],
    summary="List trained models visible to current workspace",
)
def list_trained_models(
    workspace_id: Optional[uuid.UUID] = Query(None, description="Filter by workspace ID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(TrainedModel)

    if workspace_id:
        _, membership = get_workspace_and_membership_for_user(
            workspace_id=workspace_id,
            user_id=current_user.id,
            db=db,
        )
        check_workspace_permission(membership.role, WorkspaceCapability.MODEL_VIEW)
        query = query.filter(TrainedModel.workspace_id == workspace_id)
    else:
        # Filter by workspaces where current_user has active membership
        user_workspace_ids = [
            m.workspace_id
            for m in db.query(Membership).filter(
                Membership.user_id == current_user.id,
                Membership.status == MembershipStatus.ACTIVE,
            ).all()
        ]
        query = query.filter(TrainedModel.workspace_id.in_(user_workspace_ids))

    models = query.order_by(TrainedModel.created_at.desc()).limit(100).all()

    results = []
    for m in models:
        val_score = None
        if m.validation_metrics and "mean_score" in m.validation_metrics:
            val_score = m.validation_metrics["mean_score"]

        results.append(
            TrainedModelSummary(
                id=m.id,
                model_name=m.model_name,
                algorithm=m.algorithm,
                task_type=m.task_type,
                target_column=m.target_column,
                version=m.version,
                is_recommended=m.is_recommended,
                status=m.status,
                validation_score=val_score,
                test_metrics=m.test_metrics or {},
                training_duration_seconds=m.training_duration_seconds,
                created_at=m.created_at,
            )
        )
    return results


@router.get(
    "/models/{model_id}",
    response_model=TrainedModelDetail,
    summary="Get full metadata, parameters, and metrics for a trained model",
)
def get_trained_model(
    model_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model, _ = _get_model_and_verify_access(
        model_id=model_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.MODEL_VIEW,
    )
    return model


@router.get(
    "/models/{model_id}/evaluations",
    response_model=List[ModelEvaluationResponse],
    summary="Retrieve evaluation history and diagnostic chart data for a model",
)
def get_model_evaluations(
    model_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model, _ = _get_model_and_verify_access(
        model_id=model_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.MODEL_VIEW,
    )
    return model.evaluations


@router.post(
    "/models/{model_id}/predict",
    response_model=ModelPredictionResponse,
    summary="Make batch predictions using an authorized pre-trained model",
)
def predict_model_inference(
    model_id: uuid.UUID,
    payload: ModelPredictionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model, _ = _get_model_and_verify_access(
        model_id=model_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.MODEL_PREDICT,
    )

    try:
        prediction_result = predict_with_model(
            db=db,
            model=model,
            records=payload.records,
        )
        return prediction_result
    except PredictionError as pe:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(pe),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Inference execution failed: {public_error(exc)}",
        )


@router.get(
    "/models/{model_id}/feature-importance",
    summary="Retrieve ranked feature importance and interpretability explanations",
)
def get_model_feature_importance(
    model_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model, _ = _get_model_and_verify_access(
        model_id=model_id,
        user=current_user,
        db=db,
        capability=WorkspaceCapability.MODEL_VIEW,
    )

    return {
        "model_id": str(model.id),
        "model_name": model.model_name,
        "algorithm": model.algorithm,
        "feature_importance": model.feature_importance or [],
        "epistemic_warning": (
            "Feature importance reflects statistical predictive utility within this model architecture "
            "and does NOT demonstrate or imply a causal mechanism."
        ),
    }

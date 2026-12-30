"""Lookup of the newest *completed* analysis results for the current version of a dataset."""
import uuid
from typing import Any, Dict, Iterable, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.analysis import AnalysisResult, AnalysisStatus, AnalysisType
from app.db.models.anomaly import AnomalyDetectionRun, AnomalyRunStatus
from app.db.models.dataset import Dataset
from app.db.models.forecast import ForecastRun, ForecastRunStatus
from app.db.models.ml import ModelEvaluation, ModelTrainingRun, TrainedModel, TrainingRunStatus


def _latest(db: Session, model: Any, workspace_id: uuid.UUID, dataset_id: Optional[uuid.UUID],
            version: Optional[int], *conditions: Any) -> Optional[Any]:
    query = select(model).where(model.workspace_id == workspace_id, *conditions)
    if dataset_id:
        query = query.where(model.dataset_id == dataset_id)
    if version is not None:
        query = query.where(model.dataset_version == version)
    return db.scalars(query.order_by(model.created_at.desc()).limit(1)).first()


def latest_analysis(db: Session, workspace_id: uuid.UUID, dataset_id: uuid.UUID, version: Optional[int],
                    analysis_type: str) -> Optional[AnalysisResult]:
    return _latest(db, AnalysisResult, workspace_id, dataset_id, version,
                   AnalysisResult.analysis_type == analysis_type,
                   AnalysisResult.status == AnalysisStatus.COMPLETED)


def latest_quality_scores(db: Session, datasets: Iterable[Dataset]) -> Dict[uuid.UUID, float]:
    """Overall quality score per dataset, for datasets whose current version has been checked."""
    versions = {d.id: d.active_version for d in datasets}
    rows = db.execute(
        select(AnalysisResult.dataset_id, AnalysisResult.dataset_version, AnalysisResult.result)
        .where(AnalysisResult.dataset_id.in_(versions), AnalysisResult.analysis_type == AnalysisType.QUALITY,
               AnalysisResult.status == AnalysisStatus.COMPLETED)
        .order_by(AnalysisResult.created_at)
    )
    scores: Dict[uuid.UUID, float] = {}
    for dataset_id, version, result in rows:
        overall = (((result or {}).get("quality") or {}).get("scores") or {}).get("overall")
        if version == versions[dataset_id] and overall is not None:
            scores[dataset_id] = overall
    return scores


def latest_training_run(db: Session, workspace_id: uuid.UUID, dataset_id: Optional[uuid.UUID],
                        version: Optional[int] = None) -> Optional[ModelTrainingRun]:
    return _latest(db, ModelTrainingRun, workspace_id, dataset_id, version,
                   ModelTrainingRun.status == TrainingRunStatus.COMPLETED)


def latest_anomaly_run(db: Session, workspace_id: uuid.UUID, dataset_id: Optional[uuid.UUID],
                       version: Optional[int] = None) -> Optional[AnomalyDetectionRun]:
    return _latest(db, AnomalyDetectionRun, workspace_id, dataset_id, version,
                   AnomalyDetectionRun.status == AnomalyRunStatus.COMPLETED)


def latest_forecast_run(db: Session, workspace_id: uuid.UUID, dataset_id: Optional[uuid.UUID],
                        version: Optional[int] = None) -> Optional[ForecastRun]:
    return _latest(db, ForecastRun, workspace_id, dataset_id, version,
                   ForecastRun.status == ForecastRunStatus.COMPLETED)


def cv_score(model: TrainedModel) -> Optional[float]:
    """Mean cross-validation score; None when cross-validation did not produce one."""
    metrics = model.validation_metrics or {}
    return None if metrics.get("error") else metrics.get("mean_score")


def ranked_models(db: Session, run: ModelTrainingRun) -> List[TrainedModel]:
    """Models of a run, recommended one first, then by cross-validation score."""
    models = list(db.scalars(select(TrainedModel).where(TrainedModel.training_run_id == run.id)))

    def rank(m: TrainedModel) -> Tuple[bool, bool, float]:
        score = cv_score(m)
        return (not m.is_recommended, score is None, -(score or 0.0))

    return sorted(models, key=rank)


def model_evaluation(db: Session, model: TrainedModel) -> Optional[ModelEvaluation]:
    return db.scalars(
        select(ModelEvaluation).where(ModelEvaluation.model_id == model.id)
        .order_by(ModelEvaluation.created_at.desc()).limit(1)
    ).first()

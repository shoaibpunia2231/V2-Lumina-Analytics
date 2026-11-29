"""
Phase 7: Machine Learning & AutoML Services Package
"""
from app.services.ml.task_detector import detect_task_type, inspect_dataset_ml_schema
from app.services.ml.validator import validate_ml_training_request, MLValidationError
from app.services.ml.preprocessor import build_preprocessing_pipeline, extract_transformed_feature_names
from app.services.ml.algorithms import (
    SUPPORTED_CLASSIFIERS,
    SUPPORTED_REGRESSORS,
    get_available_algorithms,
    instantiate_estimator,
)
from app.services.ml.evaluator import evaluate_classifier, evaluate_regressor
from app.services.ml.explainer import compute_feature_importance, EPISTEMIC_CAUSAL_WARNING
from app.services.ml.trainer import execute_automl_training, launch_automl_training_async
from app.services.ml.predictor import predict_with_model, PredictionError

__all__ = [
    "detect_task_type",
    "inspect_dataset_ml_schema",
    "validate_ml_training_request",
    "MLValidationError",
    "build_preprocessing_pipeline",
    "extract_transformed_feature_names",
    "SUPPORTED_CLASSIFIERS",
    "SUPPORTED_REGRESSORS",
    "get_available_algorithms",
    "instantiate_estimator",
    "evaluate_classifier",
    "evaluate_regressor",
    "compute_feature_importance",
    "EPISTEMIC_CAUSAL_WARNING",
    "execute_automl_training",
    "launch_automl_training_async",
    "predict_with_model",
    "PredictionError",
]

"""
Phase 7: Supported Machine Learning Algorithms

Provides estimator factories, default configurations, and bounded hyperparameter
search spaces for both classification and regression tasks.
"""
from typing import Any, Dict, List, Optional
from sklearn.base import BaseEstimator
from sklearn.ensemble import (
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from app.db.models.ml import TaskType


SUPPORTED_CLASSIFIERS: Dict[str, Dict[str, Any]] = {
    "logistic_regression": {
        "display_name": "Logistic Regression",
        "description": "Linear classifier with L2 regularization and probability estimation.",
        "class": LogisticRegression,
        "default_params": {
            "max_iter": 1000,
            "C": 1.0,
            "solver": "lbfgs",
        },
        "param_grid": {
            "model__C": [0.1, 1.0, 10.0],
        },
    },
    "decision_tree": {
        "display_name": "Decision Tree Classifier",
        "description": "Non-linear decision tree partitioner with bounded depth.",
        "class": DecisionTreeClassifier,
        "default_params": {
            "max_depth": 6,
            "min_samples_split": 5,
        },
        "param_grid": {
            "model__max_depth": [4, 6, 10],
            "model__min_samples_split": [2, 5, 10],
        },
    },
    "random_forest": {
        "display_name": "Random Forest Classifier",
        "description": "Ensemble of decorrelated decision trees with bootstrap aggregation.",
        "class": RandomForestClassifier,
        "default_params": {
            "n_estimators": 100,
            "max_depth": 8,
            "min_samples_split": 4,
            "n_jobs": 1,
        },
        "param_grid": {
            "model__n_estimators": [50, 100],
            "model__max_depth": [5, 8, 12],
        },
    },
    "gradient_boosting": {
        "display_name": "Gradient Boosting Classifier",
        "description": "Sequential boosted decision trees optimizing pseudo-residuals.",
        "class": GradientBoostingClassifier,
        "default_params": {
            "n_estimators": 80,
            "learning_rate": 0.1,
            "max_depth": 4,
        },
        "param_grid": {
            "model__n_estimators": [50, 80],
            "model__learning_rate": [0.05, 0.1],
            "model__max_depth": [3, 4],
        },
    },
}

SUPPORTED_REGRESSORS: Dict[str, Dict[str, Any]] = {
    "linear_regression": {
        "display_name": "Linear Regression",
        "description": "Ordinary Least Squares continuous target estimation.",
        "class": LinearRegression,
        "default_params": {},
        "param_grid": {},
    },
    "decision_tree": {
        "display_name": "Decision Tree Regressor",
        "description": "Mean squared error partition tree with bounded depth.",
        "class": DecisionTreeRegressor,
        "default_params": {
            "max_depth": 6,
            "min_samples_split": 5,
        },
        "param_grid": {
            "model__max_depth": [4, 6, 10],
            "model__min_samples_split": [2, 5],
        },
    },
    "random_forest": {
        "display_name": "Random Forest Regressor",
        "description": "Averaged ensemble of regression trees reducing variance.",
        "class": RandomForestRegressor,
        "default_params": {
            "n_estimators": 100,
            "max_depth": 8,
            "min_samples_split": 4,
            "n_jobs": 1,
        },
        "param_grid": {
            "model__n_estimators": [50, 100],
            "model__max_depth": [5, 8],
        },
    },
    "gradient_boosting": {
        "display_name": "Gradient Boosting Regressor",
        "description": "Gradient boosting machine optimizing squared error loss.",
        "class": GradientBoostingRegressor,
        "default_params": {
            "n_estimators": 80,
            "learning_rate": 0.1,
            "max_depth": 4,
        },
        "param_grid": {
            "model__n_estimators": [50, 80],
            "model__learning_rate": [0.05, 0.1],
        },
    },
}


def get_available_algorithms(task_type: str) -> List[Dict[str, str]]:
    """Returns metadata for algorithms matching the task type."""
    registry = SUPPORTED_CLASSIFIERS if task_type == TaskType.CLASSIFICATION else SUPPORTED_REGRESSORS
    return [
        {
            "algorithm": k,
            "display_name": v["display_name"],
            "description": v["description"],
        }
        for k, v in registry.items()
    ]


def instantiate_estimator(
    algorithm: str,
    task_type: str,
    random_state: int = 42,
    custom_params: Optional[Dict[str, Any]] = None,
) -> BaseEstimator:
    """
    Instantiates the requested scikit-learn estimator with reproducible seed
    and sensible default hyperparameters.
    """
    registry = SUPPORTED_CLASSIFIERS if task_type == TaskType.CLASSIFICATION else SUPPORTED_REGRESSORS
    if algorithm not in registry:
        raise ValueError(
            f"Unsupported algorithm '{algorithm}' for task '{task_type}'. "
            f"Available: {list(registry.keys())}"
        )

    algo_info = registry[algorithm]
    estimator_cls = algo_info["class"]
    params = dict(algo_info["default_params"])

    # Inject random_state if supported
    if "random_state" in estimator_cls().get_params():
        params["random_state"] = random_state

    if custom_params:
        params.update(custom_params)

    return estimator_cls(**params)

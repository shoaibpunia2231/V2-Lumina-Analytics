"""
Phase 7: Unit Tests for AutoML and Model Evaluation Engine

Tests task detection, schema inspection, pre-training validation,
leakage-free preprocessing, algorithms, metrics evaluation, feature importance,
and model inference.
"""
import numpy as np
import pandas as pd
import pytest
from sklearn.pipeline import Pipeline

from app.db.models.ml import TaskType
from app.services.ml.algorithms import (
    SUPPORTED_CLASSIFIERS,
    SUPPORTED_REGRESSORS,
    get_available_algorithms,
    instantiate_estimator,
)
from app.services.ml.evaluator import evaluate_classifier, evaluate_regressor
from app.services.ml.explainer import EPISTEMIC_CAUSAL_WARNING, compute_feature_importance
from app.services.ml.preprocessor import (
    build_preprocessing_pipeline,
    extract_transformed_feature_names,
)
from app.services.ml.task_detector import detect_task_type, inspect_dataset_ml_schema
from app.services.ml.validator import MLValidationError, validate_ml_training_request


# ─── 1. Task Detection Tests ──────────────────────────────────────────────────

def test_detect_task_type_binary_classification():
    # Boolean series
    bool_s = pd.Series([True, False, True, True, False])
    task, warnings = detect_task_type(bool_s)
    assert task == TaskType.CLASSIFICATION

    # Binary numeric (0/1)
    num_s = pd.Series([0, 1, 1, 0, 1, 0, 0, 1])
    task, warnings = detect_task_type(num_s)
    assert task == TaskType.CLASSIFICATION

    # Binary strings
    str_s = pd.Series(["yes", "no", "yes", "yes", "no"])
    task, warnings = detect_task_type(str_s)
    assert task == TaskType.CLASSIFICATION


def test_detect_task_type_multiclass():
    # Categorical classes
    multi_s = pd.Series(["red", "blue", "green", "red", "yellow", "blue", "green"] * 10)
    task, warnings = detect_task_type(multi_s)
    assert task == TaskType.CLASSIFICATION


def test_detect_task_type_regression():
    # Continuous floats
    rng = np.random.RandomState(42)
    cont_s = pd.Series(rng.normal(loc=50.0, scale=10.0, size=100))
    task, warnings = detect_task_type(cont_s)
    assert task == TaskType.REGRESSION


def test_detect_task_type_constant_and_empty():
    const_s = pd.Series([1, 1, 1, 1])
    task, warnings = detect_task_type(const_s)
    assert len(warnings) > 0
    assert "unique value" in warnings[0].lower()

    empty_s = pd.Series([None, None, None])
    task, warnings = detect_task_type(empty_s)
    assert len(warnings) > 0


def test_inspect_dataset_ml_schema():
    df = pd.DataFrame({
        "id": [f"user_{i}" for i in range(100)],
        "age": np.random.randint(20, 70, size=100),
        "income": np.random.normal(50000, 15000, size=100),
        "churn": np.random.choice([0, 1], size=100),
        "const_col": ["fixed"] * 100,
    })

    schema = inspect_dataset_ml_schema(df, target_column="churn")
    assert schema["total_rows"] == 100
    assert schema["total_columns"] == 5
    assert len(schema["columns"]) == 5

    # Check identifier detected
    id_col = next(c for c in schema["columns"] if c["name"] == "id")
    assert id_col["is_identifier"] is True
    assert id_col["eligible_feature"] is False

    # Check constant detected
    const_col = next(c for c in schema["columns"] if c["name"] == "const_col")
    assert const_col["is_constant"] is True
    assert const_col["eligible_feature"] is False

    # Selected target analysis
    assert schema["selected_target_analysis"] is not None
    assert schema["selected_target_analysis"]["inferred_task_type"] == TaskType.CLASSIFICATION
    assert schema["selected_target_analysis"]["unique_classes_count"] == 2


# ─── 2. Validation Tests ──────────────────────────────────────────────────────

def test_validate_ml_training_request_valid():
    df = pd.DataFrame({
        "feature_1": np.random.normal(0, 1, 100),
        "feature_2": np.random.choice(["A", "B", "C"], 100),
        "target": np.random.choice([0, 1], 100),
    })

    res = validate_ml_training_request(
        df=df,
        target_column="target",
        task_type="classification",
        test_size=0.2,
        cv_folds=5,
    )
    assert res["is_valid"] is True
    assert len(res["errors"]) == 0
    assert set(res["validated_features"]) == {"feature_1", "feature_2"}


def test_validate_ml_training_request_invalid_target():
    df = pd.DataFrame({"feat": [1, 2, 3], "target": [1, 2, 3]})
    # Non-existent target
    res = validate_ml_training_request(df=df, target_column="missing_col")
    assert res["is_valid"] is False
    assert any("does not exist" in e for e in res["errors"])

    # Constant target
    df_const = pd.DataFrame({"feat": range(20), "target": [1] * 20})
    res_const = validate_ml_training_request(df=df_const, target_column="target")
    assert res_const["is_valid"] is False
    assert any("unique value" in e for e in res_const["errors"])


def test_validate_ml_training_leakage_detection():
    target = np.random.normal(50, 10, 50)
    df = pd.DataFrame({
        "leak_col": target + 0.0000001,  # near-perfect correlation
        "good_col": np.random.normal(0, 1, 50),
        "target": target,
    })

    res = validate_ml_training_request(df=df, target_column="target", task_type="regression")
    assert res["is_valid"] is True
    assert any("near-perfect correlation" in w for w in res["warnings"])


# ─── 3. Preprocessing Tests ───────────────────────────────────────────────────

def test_preprocessing_pipeline_fit_and_transform():
    train_df = pd.DataFrame({
        "num_1": [1.0, 2.0, np.nan, 4.0, 5.0],
        "cat_1": ["apple", "banana", "apple", np.nan, "banana"],
    })
    test_df = pd.DataFrame({
        "num_1": [np.nan, 3.0],
        "cat_1": ["apple", "unseen_fruit"],  # test unseen category handling
    })

    preprocessor = build_preprocessing_pipeline(
        numeric_features=["num_1"],
        categorical_features=["cat_1"],
    )

    # Fit strictly on train data
    preprocessor.fit(train_df)
    train_trans = preprocessor.transform(train_df)
    test_trans = preprocessor.transform(test_df)

    assert not np.isnan(train_trans).any()
    assert not np.isnan(test_trans).any()
    assert train_trans.shape[0] == 5
    assert test_trans.shape[0] == 2

    # Check transformed feature names
    names = extract_transformed_feature_names(preprocessor, ["num_1"], ["cat_1"])
    assert len(names) == train_trans.shape[1]
    assert "num_1" in names[0]


# ─── 4. Algorithm Factory Tests ───────────────────────────────────────────────

def test_algorithm_registry_and_instantiation():
    class_algos = get_available_algorithms(TaskType.CLASSIFICATION)
    reg_algos = get_available_algorithms(TaskType.REGRESSION)

    assert len(class_algos) >= 4
    assert len(reg_algos) >= 4

    # Instantiate classifier
    rf_clf = instantiate_estimator("random_forest", TaskType.CLASSIFICATION, random_state=123)
    assert rf_clf.random_state == 123

    # Instantiate regressor
    lr_reg = instantiate_estimator("linear_regression", TaskType.REGRESSION)
    assert lr_reg is not None


# ─── 5. Evaluation Metrics Tests ──────────────────────────────────────────────

def test_evaluate_binary_classifier():
    y_true = np.array([0, 1, 0, 1, 0, 1, 0, 1])
    y_pred = np.array([0, 1, 0, 0, 0, 1, 0, 1])
    y_prob = np.array([
        [0.9, 0.1],
        [0.2, 0.8],
        [0.8, 0.2],
        [0.6, 0.4],
        [0.95, 0.05],
        [0.1, 0.9],
        [0.85, 0.15],
        [0.3, 0.7],
    ])

    metrics, diag, warnings = evaluate_classifier(y_true, y_pred, y_prob=y_prob, classes=np.array([0, 1]))

    assert metrics["accuracy"] == 0.875
    assert metrics["roc_auc"] is not None
    assert metrics["roc_auc"] > 0.8
    assert diag["binary_confusion_matrix"] is not None
    assert diag["binary_confusion_matrix"]["tp"] == 3
    assert diag["binary_confusion_matrix"]["fn"] == 1
    assert diag["roc_curve"] is not None
    assert len(diag["roc_curve"]["fpr"]) > 0


def test_evaluate_multiclass_classifier():
    y_true = np.array([0, 1, 2, 0, 1, 2, 0, 1, 2])
    y_pred = np.array([0, 1, 1, 0, 1, 2, 0, 1, 2])
    y_prob = np.array([
        [0.8, 0.1, 0.1],
        [0.1, 0.8, 0.1],
        [0.1, 0.7, 0.2],
        [0.9, 0.05, 0.05],
        [0.1, 0.8, 0.1],
        [0.1, 0.1, 0.8],
        [0.7, 0.2, 0.1],
        [0.2, 0.7, 0.1],
        [0.1, 0.2, 0.7],
    ])

    metrics, diag, warnings = evaluate_classifier(y_true, y_pred, y_prob=y_prob, classes=np.array([0, 1, 2]))
    assert metrics["n_classes"] == 3
    assert metrics["accuracy"] == round(8 / 9, 4)
    assert metrics["f1_macro"] is not None
    assert len(diag["confusion_matrix"]) == 3


def test_evaluate_regressor():
    y_true = np.array([10.0, 20.0, 30.0, 40.0, 50.0])
    y_pred = np.array([12.0, 19.0, 29.0, 42.0, 48.0])

    metrics, diag, warnings = evaluate_regressor(y_true, y_pred)
    assert metrics["mae"] is not None
    assert metrics["mse"] is not None
    assert metrics["rmse"] is not None
    assert metrics["r2"] is not None
    assert metrics["r2"] > 0.95
    assert metrics["mape"] is not None
    assert len(diag["actual_vs_predicted"]) == 5
    assert len(diag["residual_scatter"]) == 5
    assert len(diag["residual_histogram"]) > 0


def test_evaluate_regressor_mape_zero_handling():
    # Target contains zero -> MAPE must be flagged as unsuitable
    y_true = np.array([0.0, 10.0, 20.0, 30.0])
    y_pred = np.array([1.0, 11.0, 21.0, 31.0])

    metrics, diag, warnings = evaluate_regressor(y_true, y_pred)
    assert metrics["mape"] is None
    assert any("zero or near-zero" in w for w in warnings)


# ─── 6. Feature Importance Tests ──────────────────────────────────────────────

def test_compute_feature_importance_tree():
    from sklearn.ensemble import RandomForestClassifier

    X = pd.DataFrame({
        "important_feat": [1, 2, 3, 4, 10, 11, 12, 13] * 5,
        "noise_feat": np.random.normal(0, 1, 40),
    })
    y = np.array([0, 0, 0, 0, 1, 1, 1, 1] * 5)

    clf = RandomForestClassifier(n_estimators=10, random_state=42)
    clf.fit(X, y)

    pipe = Pipeline([("model", clf)])
    imp_list, method, warnings = compute_feature_importance(
        fitted_pipeline=pipe,
        original_features=["important_feat", "noise_feat"],
        transformed_feature_names=["important_feat", "noise_feat"],
    )

    assert method == "tree_gini_gain"
    assert len(imp_list) == 2
    assert imp_list[0]["feature"] == "important_feat"
    assert imp_list[0]["rank"] == 1
    assert EPISTEMIC_CAUSAL_WARNING in warnings

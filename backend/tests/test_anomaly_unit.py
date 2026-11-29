"""
Phase 8: Unit Tests for Anomaly Detection Engine

Tests statistical detectors (Z-score, Modified Z-score, IQR, Rolling thresholds),
machine learning detectors (Isolation Forest, LOF, One-Class SVM),
advanced detectors (DBSCAN, Ensemble), validation safeguards, and edge cases.
"""
import numpy as np
import pandas as pd
import pytest

from app.db.models.anomaly import AnomalyAlgorithm, AnomalySeverity
from app.services.anomaly.algorithms import (
    DBSCANDetector,
    EnsembleDetector,
    IQRDetector,
    IsolationForestDetector,
    LocalOutlierFactorDetector,
    ModifiedZScoreDetector,
    OneClassSVMDetector,
    RollingStatisticalDetector,
    ZScoreDetector,
    _classify_severity,
    run_anomaly_detector,
)
from app.services.anomaly.validator import (
    AnomalyValidationError,
    inspect_dataset_anomaly_schema,
    validate_anomaly_detection_request,
)


@pytest.fixture
def synthetic_anomaly_data():
    """
    Deterministic dataset with 100 normal observations (mean=50, std=5)
    and 5 planted extreme outliers.
    """
    rng = np.random.RandomState(42)
    normal_x = rng.normal(loc=50.0, scale=5.0, size=100)
    normal_y = rng.normal(loc=100.0, scale=10.0, size=100)

    # 5 extreme outliers
    outliers_x = np.array([120.0, -20.0, 150.0, 50.0, 52.0])
    outliers_y = np.array([100.0, 95.0, 250.0, 300.0, -80.0])

    all_x = np.concatenate([normal_x, outliers_x])
    all_y = np.concatenate([normal_y, outliers_y])

    dates = pd.date_range("2026-01-01", periods=105, freq="D")

    return pd.DataFrame({
        "timestamp": dates,
        "feature_x": all_x,
        "feature_y": all_y,
    })


# ─── 1. Statistical Detectors Tests ───────────────────────────────────────────

def test_z_score_detector(synthetic_anomaly_data):
    features = ["feature_x", "feature_y"]
    X = synthetic_anomaly_data[features].to_numpy()

    detector = ZScoreDetector(threshold=3.0)
    is_anomaly, scores, contributions, warnings = detector.fit_predict(X, features)

    assert len(is_anomaly) == 105
    assert len(scores) == 105
    assert np.all((scores >= 0.0) & (scores <= 1.0))
    # Planted outliers at indices 100, 101, 102 should be flagged
    assert is_anomaly[100] == 1  # x=120 vs mean=50
    assert is_anomaly[102] == 1  # x=150, y=250


def test_modified_z_score_detector(synthetic_anomaly_data):
    features = ["feature_x", "feature_y"]
    X = synthetic_anomaly_data[features].to_numpy()

    detector = ModifiedZScoreDetector(threshold=3.5)
    is_anomaly, scores, contributions, warnings = detector.fit_predict(X, features)

    assert len(is_anomaly) == 105
    assert np.sum(is_anomaly) >= 3
    assert is_anomaly[100] == 1
    assert is_anomaly[101] == 1


def test_iqr_detector(synthetic_anomaly_data):
    features = ["feature_x", "feature_y"]
    X = synthetic_anomaly_data[features].to_numpy()

    detector = IQRDetector(iqr_multiplier=1.5)
    is_anomaly, scores, contributions, warnings = detector.fit_predict(X, features)

    assert len(is_anomaly) == 105
    assert is_anomaly[100] == 1
    assert is_anomaly[102] == 1


def test_rolling_statistical_detector(synthetic_anomaly_data):
    features = ["feature_x"]
    X = synthetic_anomaly_data[features].to_numpy()

    detector = RollingStatisticalDetector(window_size=7, threshold=3.0)
    is_anomaly, scores, contributions, warnings = detector.fit_predict(X, features)

    assert len(is_anomaly) == 105
    assert is_anomaly[100] == 1  # Sudden jump to 120 from ~50


# ─── 2. Machine Learning Detectors Tests ──────────────────────────────────────

def test_isolation_forest_detector(synthetic_anomaly_data):
    features = ["feature_x", "feature_y"]
    X = synthetic_anomaly_data[features].to_numpy()

    detector = IsolationForestDetector(contamination=0.05, random_state=42)
    is_anomaly, scores, contributions, warnings = detector.fit_predict(X, features)

    assert len(is_anomaly) == 105
    assert np.sum(is_anomaly) > 0
    # Placed extreme outlier index 102
    assert is_anomaly[102] == 1
    assert scores[102] > 0.5


def test_local_outlier_factor_detector(synthetic_anomaly_data):
    features = ["feature_x", "feature_y"]
    X = synthetic_anomaly_data[features].to_numpy()

    detector = LocalOutlierFactorDetector(contamination=0.05, n_neighbors=15)
    is_anomaly, scores, contributions, warnings = detector.fit_predict(X, features)

    assert len(is_anomaly) == 105
    assert np.sum(is_anomaly) > 0
    assert is_anomaly[102] == 1


def test_one_class_svm_detector(synthetic_anomaly_data):
    features = ["feature_x", "feature_y"]
    X = synthetic_anomaly_data[features].to_numpy()

    detector = OneClassSVMDetector(contamination=0.05)
    is_anomaly, scores, contributions, warnings = detector.fit_predict(X, features)

    assert len(is_anomaly) == 105
    assert np.sum(is_anomaly) > 0


# ─── 3. Advanced Detectors Tests ──────────────────────────────────────────────

def test_dbscan_detector(synthetic_anomaly_data):
    features = ["feature_x", "feature_y"]
    X = synthetic_anomaly_data[features].to_numpy()

    detector = DBSCANDetector(eps=1.5, min_samples=5)
    is_anomaly, scores, contributions, warnings = detector.fit_predict(X, features)

    assert len(is_anomaly) == 105
    assert is_anomaly[102] == 1  # (150, 250) is far away from cluster


def test_ensemble_detector(synthetic_anomaly_data):
    features = ["feature_x", "feature_y"]
    X = synthetic_anomaly_data[features].to_numpy()

    detector = EnsembleDetector(contamination=0.05, vote_threshold=0.5)
    is_anomaly, scores, contributions, warnings = detector.fit_predict(X, features)

    assert len(is_anomaly) == 105
    assert is_anomaly[102] == 1


# ─── 4. Severity & Edge Cases ─────────────────────────────────────────────────

def test_classify_severity():
    assert _classify_severity(0.92, True) == AnomalySeverity.HIGH
    assert _classify_severity(0.65, True) == AnomalySeverity.MEDIUM
    assert _classify_severity(0.35, True) == AnomalySeverity.LOW
    assert _classify_severity(0.95, False) == "normal"


def test_constant_and_zero_variance():
    df_const = pd.DataFrame({
        "const_val": [10.0] * 50,
        "varied_val": list(range(50)),
    })
    is_anomaly, scores, contributions, warnings = run_anomaly_detector(
        df=df_const,
        algorithm="z_score",
        features=["const_val", "varied_val"],
    )
    assert len(is_anomaly) == 50
    # Should produce warning about near-zero variance
    assert any("near-zero" in w.lower() for w in warnings)


def test_missing_values_and_infinities():
    df_nans = pd.DataFrame({
        "val": [10.0, np.nan, 12.0, np.inf, 11.0, 10.5, 9.8, -np.inf, 100.0, 10.2],
    })
    is_anomaly, scores, contributions, warnings = run_anomaly_detector(
        df=df_nans,
        algorithm="iqr",
        features=["val"],
    )
    assert len(is_anomaly) == 10
    # Index 8 (value 100.0) should be an anomaly
    assert is_anomaly[8] == 1


# ─── 5. Schema Inspection & Validation Tests ─────────────────────────────────

def test_inspect_dataset_anomaly_schema(synthetic_anomaly_data):
    schema = inspect_dataset_anomaly_schema(synthetic_anomaly_data)
    assert schema["total_rows"] == 105
    assert "feature_x" in schema["recommended_features"]
    assert "feature_y" in schema["recommended_features"]
    assert "timestamp" in schema["recommended_timestamps"]


def test_validate_anomaly_detection_request():
    df = pd.DataFrame({"x": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]})

    # Valid request
    res = validate_anomaly_detection_request(
        df=df,
        algorithm="z_score",
        selected_features=["x"],
        configuration={"threshold": 2.5},
    )
    assert res["is_valid"] is True
    assert res["configuration"]["threshold"] == 2.5

    # Invalid algorithm
    res_bad_algo = validate_anomaly_detection_request(
        df=df,
        algorithm="magical_detector",
    )
    assert res_bad_algo["is_valid"] is False

    # Non-existent feature
    res_bad_feat = validate_anomaly_detection_request(
        df=df,
        algorithm="iqr",
        selected_features=["non_existent_column"],
    )
    assert res_bad_feat["is_valid"] is False


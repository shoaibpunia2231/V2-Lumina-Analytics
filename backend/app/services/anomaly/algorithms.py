"""
Phase 8: Anomaly Detection Algorithms Implementation

Implements:
1. Statistical Methods:
   - Z-Score
   - Modified Z-Score (Median Absolute Deviation)
   - Interquartile Range (IQR)
   - Rolling Statistical Thresholds (Time-Aware)
2. Machine Learning Methods:
   - Isolation Forest
   - Local Outlier Factor (LOF)
   - One-Class Support Vector Machine (One-Class SVM)
3. Advanced Methods:
   - DBSCAN-based Outlier Identification
   - Ensemble Anomaly Detection (Consensus Voting & Normalized Scoring)

Includes documented, normalized [0, 1] anomaly scores and explainable feature contributions.
"""
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.cluster import DBSCAN
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import RobustScaler, StandardScaler
from sklearn.svm import OneClassSVM

from app.db.models.anomaly import AnomalyAlgorithm, AnomalySeverity


def _impute_and_clean_matrix(
    df: pd.DataFrame,
    features: List[str],
) -> Tuple[np.ndarray, List[str]]:
    """
    Extracts numeric matrix for selected features, imputing missing values with median
    and clipping infinities to 99.9th / 0.1th percentiles.
    """
    warnings: List[str] = []
    sub_df = df[features].copy()

    for col in features:
        s = sub_df[col].astype(float)
        # Handle infinities
        finite_vals = s[np.isfinite(s)]
        if len(finite_vals) > 0:
            v_max = float(finite_vals.max())
            v_min = float(finite_vals.min())
            s = s.replace([np.inf], v_max * 1.5 if v_max > 0 else 1.0)
            s = s.replace([-np.inf], v_min * 1.5 if v_min < 0 else -1.0)
        else:
            s = s.replace([np.inf, -np.inf], 0.0)

        # Handle nulls with median
        if s.isna().any():
            median_val = float(s.dropna().median()) if len(s.dropna()) > 0 else 0.0
            s = s.fillna(median_val)

        sub_df[col] = s

    return sub_df.to_numpy(dtype=float), warnings


def _classify_severity(score: float, is_anomaly: bool) -> str:
    """
    Assigns documented severity label based on normalized score:
    - High: score >= 0.80 and is_anomaly
    - Medium: score >= 0.50 and is_anomaly
    - Low: is_anomaly with score < 0.50
    - If not an anomaly, severity is empty string or "normal".
    """
    if not is_anomaly:
        return "normal"
    if score >= 0.80:
        return AnomalySeverity.HIGH
    if score >= 0.50:
        return AnomalySeverity.MEDIUM
    return AnomalySeverity.LOW


# ─── 1. STATISTICAL DETECTORS ──────────────────────────────────────────────────

class ZScoreDetector:
    """
    Standard Z-Score detector: z = (x - mean) / std.
    Flags observation if |z| > threshold (default 3.0).
    Assumes approximately Gaussian distribution.
    """
    def __init__(self, threshold: float = 3.0):
        self.threshold = float(threshold)

    def fit_predict(
        self,
        X: np.ndarray,
        features: List[str],
    ) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, float]], List[str]]:
        warnings: List[str] = []
        n_rows, n_cols = X.shape

        means = np.mean(X, axis=0)
        stds = np.std(X, axis=0)

        # Handle zero or near-zero variance
        valid_std = stds > 1e-9
        if not np.all(valid_std):
            zero_cols = [features[i] for i in range(n_cols) if not valid_std[i]]
            warnings.append(
                f"Features {zero_cols} have near-zero variance (std < 1e-9); they were excluded from Z-score."
            )

        # Compute z-scores per column
        z_scores = np.zeros_like(X)
        for i in range(n_cols):
            if valid_std[i]:
                z_scores[:, i] = (X[:, i] - means[i]) / stds[i]
            else:
                z_scores[:, i] = 0.0

        abs_z = np.abs(z_scores)

        # Overall anomaly score: normalized max z-score
        max_abs_z = np.max(abs_z, axis=1) if n_cols > 1 else abs_z[:, 0]
        is_anomaly = (max_abs_z > self.threshold).astype(int)

        # Normalize score into [0, 1] using min-max scaling relative to threshold
        # Score = 0.5 at threshold, 1.0 at >= 2x threshold
        norm_scores = np.clip(max_abs_z / (self.threshold * 2.0), 0.0, 1.0)
        norm_scores = np.round(norm_scores, 4)

        # Feature contributions: individual |z| per feature
        contributions: List[Dict[str, float]] = []
        for r in range(n_rows):
            row_dict = {features[c]: round(float(abs_z[r, c]), 3) for c in range(n_cols)}
            contributions.append(row_dict)

        return is_anomaly, norm_scores, contributions, warnings


class ModifiedZScoreDetector:
    """
    Modified Z-score using Median Absolute Deviation (MAD).
    M_z = 0.6745 * |x - median| / MAD.
    More robust against extreme outliers than standard Z-score.
    Flags observation if M_z > threshold (default 3.5).
    """
    def __init__(self, threshold: float = 3.5):
        self.threshold = float(threshold)

    def fit_predict(
        self,
        X: np.ndarray,
        features: List[str],
    ) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, float]], List[str]]:
        warnings: List[str] = []
        n_rows, n_cols = X.shape

        medians = np.median(X, axis=0)
        abs_diffs = np.abs(X - medians)
        mads = np.median(abs_diffs, axis=0)

        mod_z_scores = np.zeros_like(X)
        for i in range(n_cols):
            mad = mads[i]
            if mad > 1e-9:
                mod_z_scores[:, i] = 0.6745 * abs_diffs[:, i] / mad
            else:
                # Fallback to mean absolute deviation if MAD is zero
                mean_ad = np.mean(abs_diffs[:, i])
                if mean_ad > 1e-9:
                    mod_z_scores[:, i] = 0.6745 * abs_diffs[:, i] / (1.2533 * mean_ad)
                    warnings.append(
                        f"Feature '{features[i]}' has MAD=0; used mean absolute deviation fallback."
                    )
                else:
                    mod_z_scores[:, i] = 0.0
                    warnings.append(
                        f"Feature '{features[i]}' has zero dispersion; excluded from modified Z-score."
                    )

        max_mod_z = np.max(mod_z_scores, axis=1) if n_cols > 1 else mod_z_scores[:, 0]
        is_anomaly = (max_mod_z > self.threshold).astype(int)

        norm_scores = np.clip(max_mod_z / (self.threshold * 2.0), 0.0, 1.0)
        norm_scores = np.round(norm_scores, 4)

        contributions: List[Dict[str, float]] = []
        for r in range(n_rows):
            row_dict = {features[c]: round(float(mod_z_scores[r, c]), 3) for c in range(n_cols)}
            contributions.append(row_dict)

        return is_anomaly, norm_scores, contributions, warnings


class IQRDetector:
    """
    Interquartile Range (IQR) detector.
    Outlier if x < Q1 - k * IQR or x > Q3 + k * IQR.
    Default multiplier k = 1.5. Non-parametric, resistant to non-normality.
    """
    def __init__(self, iqr_multiplier: float = 1.5):
        self.k = float(iqr_multiplier)

    def fit_predict(
        self,
        X: np.ndarray,
        features: List[str],
    ) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, float]], List[str]]:
        warnings: List[str] = []
        n_rows, n_cols = X.shape

        q1 = np.percentile(X, 25, axis=0)
        q3 = np.percentile(X, 75, axis=0)
        iqr = q3 - q1

        distances = np.zeros_like(X)
        col_anomalies = np.zeros_like(X, dtype=bool)

        for i in range(n_cols):
            iqr_val = iqr[i]
            if iqr_val < 1e-9:
                warnings.append(f"Feature '{features[i]}' has IQR=0; middle 50% of data is constant.")
                continue

            lower_bound = q1[i] - self.k * iqr_val
            upper_bound = q3[i] + self.k * iqr_val

            below = X[:, i] < lower_bound
            above = X[:, i] > upper_bound

            col_anomalies[:, i] = below | above

            dist_lower = np.maximum(0.0, lower_bound - X[:, i])
            dist_upper = np.maximum(0.0, X[:, i] - upper_bound)
            distances[:, i] = (dist_lower + dist_upper) / iqr_val

        max_dist = np.max(distances, axis=1) if n_cols > 1 else distances[:, 0]
        is_anomaly = np.any(col_anomalies, axis=1).astype(int)

        # Normalize score into [0, 1]
        norm_scores = np.clip(max_dist / (self.k * 2.0), 0.0, 1.0)
        norm_scores = np.round(norm_scores, 4)

        contributions: List[Dict[str, float]] = []
        for r in range(n_rows):
            row_dict = {features[c]: round(float(distances[r, c]), 3) for c in range(n_cols)}
            contributions.append(row_dict)

        return is_anomaly, norm_scores, contributions, warnings


class RollingStatisticalDetector:
    """
    Time-series rolling statistical threshold detector.
    Computes rolling mean and standard deviation over window W.
    Flags sudden spikes and drops exceeding k standard deviations.
    """
    def __init__(self, window_size: int = 7, threshold: float = 3.0):
        self.window_size = max(3, int(window_size))
        self.threshold = float(threshold)

    def fit_predict(
        self,
        X: np.ndarray,
        features: List[str],
    ) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, float]], List[str]]:
        warnings: List[str] = []
        n_rows, n_cols = X.shape

        col_scores = np.zeros_like(X)
        col_anomalies = np.zeros_like(X, dtype=bool)

        for i in range(n_cols):
            series = pd.Series(X[:, i])
            # Shift by 1 to compute rolling mean and std strictly on historical preceding window
            shifted = series.shift(1)
            rolling_mean = shifted.rolling(window=self.window_size, min_periods=2).mean()
            rolling_std = shifted.rolling(window=self.window_size, min_periods=2).std()

            # Fill initial window with expanding mean/std
            rolling_mean = rolling_mean.fillna(series.expanding(min_periods=1).mean())
            rolling_std = rolling_std.fillna(series.expanding(min_periods=1).std()).fillna(1.0)

            # Avoid division by zero
            safe_std = np.where(rolling_std.to_numpy() > 1e-9, rolling_std.to_numpy(), 1.0)
            dev = np.abs(X[:, i] - rolling_mean.to_numpy()) / safe_std

            col_scores[:, i] = dev
            col_anomalies[:, i] = dev > self.threshold

        max_dev = np.max(col_scores, axis=1) if n_cols > 1 else col_scores[:, 0]
        is_anomaly = np.any(col_anomalies, axis=1).astype(int)

        norm_scores = np.clip(max_dev / (self.threshold * 2.0), 0.0, 1.0)
        norm_scores = np.round(norm_scores, 4)

        contributions: List[Dict[str, float]] = []
        for r in range(n_rows):
            row_dict = {features[c]: round(float(col_scores[r, c]), 3) for c in range(n_cols)}
            contributions.append(row_dict)

        return is_anomaly, norm_scores, contributions, warnings


# ─── 2. MACHINE LEARNING DETECTORS ─────────────────────────────────────────────

class IsolationForestDetector:
    """
    Isolation Forest anomaly detector.
    Partitions features using random trees. Anomalies require fewer splits to isolate.
    """
    def __init__(
        self,
        contamination: float = 0.05,
        n_estimators: int = 100,
        random_state: int = 42,
    ):
        self.contamination = contamination
        self.n_estimators = int(n_estimators)
        self.random_state = int(random_state)

    def fit_predict(
        self,
        X: np.ndarray,
        features: List[str],
    ) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, float]], List[str]]:
        warnings: List[str] = []
        n_rows, n_cols = X.shape

        scaler = RobustScaler()
        X_scaled = scaler.fit_transform(X)

        iso = IsolationForest(
            n_estimators=self.n_estimators,
            contamination=self.contamination if self.contamination > 0 else "auto",
            random_state=self.random_state,
            n_jobs=-1,
        )
        preds = iso.fit_predict(X_scaled)
        raw_scores = iso.decision_function(X_scaled)  # Lower is more anomalous

        is_anomaly = (preds == -1).astype(int)

        # Invert score so higher = more anomalous, normalized to [0, 1]
        score_min, score_max = raw_scores.min(), raw_scores.max()
        score_range = (score_max - score_min) if (score_max - score_min) > 1e-9 else 1.0
        norm_scores = np.clip(1.0 - ((raw_scores - score_min) / score_range), 0.0, 1.0)
        norm_scores = np.round(norm_scores, 4)

        # Feature contribution heuristic: distance from feature median scaled by IQR
        medians = np.median(X, axis=0)
        iqrs = np.percentile(X, 75, axis=0) - np.percentile(X, 25, axis=0)
        iqrs = np.where(iqrs > 1e-9, iqrs, 1.0)
        scaled_diffs = np.abs(X - medians) / iqrs

        contributions: List[Dict[str, float]] = []
        for r in range(n_rows):
            row_dict = {features[c]: round(float(scaled_diffs[r, c]), 3) for c in range(n_cols)}
            contributions.append(row_dict)

        return is_anomaly, norm_scores, contributions, warnings


class LocalOutlierFactorDetector:
    """
    Local Outlier Factor (LOF) detector.
    Measures the local density of an observation relative to its k nearest neighbors.
    Observations with substantially lower density than neighbors are flagged.
    """
    def __init__(
        self,
        contamination: float = 0.05,
        n_neighbors: int = 20,
    ):
        self.contamination = contamination
        self.n_neighbors = int(n_neighbors)

    def fit_predict(
        self,
        X: np.ndarray,
        features: List[str],
    ) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, float]], List[str]]:
        warnings: List[str] = []
        n_rows, n_cols = X.shape

        effective_k = min(self.n_neighbors, max(2, n_rows - 1))
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        lof = LocalOutlierFactor(
            n_neighbors=effective_k,
            contamination=self.contamination if self.contamination > 0 else "auto",
            novelty=False,
            n_jobs=-1,
        )
        preds = lof.fit_predict(X_scaled)
        negative_lof = lof.negative_outlier_factor_  # Near -1 is normal; < -1.5 is outlier

        is_anomaly = (preds == -1).astype(int)

        # Convert to positive normalized anomaly score [0, 1]
        # LOF = -negative_lof (normal around 1.0; outliers > 1.5)
        lof_scores = -negative_lof
        norm_scores = np.clip((lof_scores - 1.0) / 2.0, 0.0, 1.0)
        norm_scores = np.round(norm_scores, 4)

        medians = np.median(X, axis=0)
        stds = np.std(X, axis=0)
        stds = np.where(stds > 1e-9, stds, 1.0)
        z_abs = np.abs(X - medians) / stds

        contributions: List[Dict[str, float]] = []
        for r in range(n_rows):
            row_dict = {features[c]: round(float(z_abs[r, c]), 3) for c in range(n_cols)}
            contributions.append(row_dict)

        return is_anomaly, norm_scores, contributions, warnings


class OneClassSVMDetector:
    """
    One-Class Support Vector Machine for novelty/anomaly detection.
    Fits a hypersphere boundary enclosing normal observations in kernel space.
    """
    def __init__(
        self,
        contamination: float = 0.05,
        kernel: str = "rbf",
    ):
        self.nu = min(0.5, max(0.01, float(contamination)))
        self.kernel = kernel

    def fit_predict(
        self,
        X: np.ndarray,
        features: List[str],
    ) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, float]], List[str]]:
        warnings: List[str] = []
        n_rows, n_cols = X.shape

        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        oc_svm = OneClassSVM(
            nu=self.nu,
            kernel=self.kernel,
            gamma="scale",
        )
        preds = oc_svm.fit_predict(X_scaled)
        dist = oc_svm.decision_function(X_scaled)  # Negative is outlier

        is_anomaly = (preds == -1).astype(int)

        # Normalize score
        d_min, d_max = dist.min(), dist.max()
        d_range = (d_max - d_min) if (d_max - d_min) > 1e-9 else 1.0
        norm_scores = np.clip(1.0 - ((dist - d_min) / d_range), 0.0, 1.0)
        norm_scores = np.round(norm_scores, 4)

        medians = np.median(X, axis=0)
        iqrs = np.percentile(X, 75, axis=0) - np.percentile(X, 25, axis=0)
        iqrs = np.where(iqrs > 1e-9, iqrs, 1.0)
        diffs = np.abs(X - medians) / iqrs

        contributions: List[Dict[str, float]] = []
        for r in range(n_rows):
            row_dict = {features[c]: round(float(diffs[r, c]), 3) for c in range(n_cols)}
            contributions.append(row_dict)

        return is_anomaly, norm_scores, contributions, warnings


class DBSCANDetector:
    """
    DBSCAN density-based clustering outlier detector.
    Flags points with cluster label -1 (noise) as outliers.
    """
    def __init__(self, eps: float = 0.5, min_samples: int = 5):
        self.eps = float(eps)
        self.min_samples = int(min_samples)

    def fit_predict(
        self,
        X: np.ndarray,
        features: List[str],
    ) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, float]], List[str]]:
        warnings: List[str] = []
        n_rows, n_cols = X.shape

        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        effective_min = min(self.min_samples, max(2, n_rows - 1))
        db = DBSCAN(eps=self.eps, min_samples=effective_min, n_jobs=-1)
        labels = db.fit_predict(X_scaled)

        is_anomaly = (labels == -1).astype(int)

        # Anomaly score based on distance from core samples or cluster centers
        norm_scores = np.zeros(n_rows, dtype=float)
        if db.core_sample_indices_.size > 0:
            core_pts = X_scaled[db.core_sample_indices_]
            from sklearn.metrics import pairwise_distances
            # Sample core points if large to bound memory
            if len(core_pts) > 500:
                np.random.seed(42)
                idx = np.random.choice(len(core_pts), 500, replace=False)
                core_pts = core_pts[idx]
            min_dists = np.min(pairwise_distances(X_scaled, core_pts), axis=1)
            norm_scores = np.clip(min_dists / (self.eps * 3.0), 0.0, 1.0)
        else:
            norm_scores = is_anomaly.astype(float) * 0.8
            warnings.append("DBSCAN found zero core samples; all points treated as noise.")

        norm_scores = np.round(norm_scores, 4)

        medians = np.median(X, axis=0)
        stds = np.std(X, axis=0)
        stds = np.where(stds > 1e-9, stds, 1.0)
        diffs = np.abs(X - medians) / stds

        contributions: List[Dict[str, float]] = []
        for r in range(n_rows):
            row_dict = {features[c]: round(float(diffs[r, c]), 3) for c in range(n_cols)}
            contributions.append(row_dict)

        return is_anomaly, norm_scores, contributions, warnings


class EnsembleDetector:
    """
    Ensemble anomaly detector combining:
    1. Isolation Forest (ML)
    2. Modified Z-Score (Robust Statistical)
    3. IQR (Non-parametric Statistical)
    Votes consensus and averages normalized anomaly scores.
    """
    def __init__(self, contamination: float = 0.05, vote_threshold: float = 0.5):
        self.contamination = contamination
        self.vote_threshold = float(vote_threshold)

    def fit_predict(
        self,
        X: np.ndarray,
        features: List[str],
    ) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, float]], List[str]]:
        warnings: List[str] = []

        d1 = IsolationForestDetector(contamination=self.contamination)
        is_ano1, score1, c1, w1 = d1.fit_predict(X, features)
        warnings.extend(w1)

        d2 = ModifiedZScoreDetector()
        is_ano2, score2, c2, w2 = d2.fit_predict(X, features)
        warnings.extend(w2)

        d3 = IQRDetector()
        is_ano3, score3, c3, w3 = d3.fit_predict(X, features)
        warnings.extend(w3)

        # Average normalized scores
        avg_scores = (score1 + score2 + score3) / 3.0
        avg_scores = np.round(avg_scores, 4)

        # Vote fraction
        votes = (is_ano1 + is_ano2 + is_ano3) / 3.0
        is_anomaly = (votes >= self.vote_threshold).astype(int)

        # Merge contributions
        contributions: List[Dict[str, float]] = []
        n_rows, n_cols = X.shape
        for r in range(n_rows):
            merged_row = {}
            for f in features:
                v = (c1[r].get(f, 0.0) + c2[r].get(f, 0.0) + c3[r].get(f, 0.0)) / 3.0
                merged_row[f] = round(v, 3)
            contributions.append(merged_row)

        return is_anomaly, avg_scores, contributions, warnings


def run_anomaly_detector(
    df: pd.DataFrame,
    algorithm: str,
    features: List[str],
    configuration: Optional[Dict[str, Any]] = None,
) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, float]], List[str]]:
    """
    Factory function instantiating and executing the requested anomaly detection algorithm.
    Returns:
    - is_anomaly (np.ndarray of int 0 or 1)
    - anomaly_scores (np.ndarray of float [0, 1])
    - feature_contributions (List of dict per row)
    - warnings (List of str)
    """
    cfg = configuration or {}
    algo = algorithm.lower().strip()

    X, clean_warnings = _impute_and_clean_matrix(df, features)

    if algo == AnomalyAlgorithm.Z_SCORE:
        detector = ZScoreDetector(threshold=cfg.get("threshold", 3.0))
    elif algo == AnomalyAlgorithm.MODIFIED_Z_SCORE:
        detector = ModifiedZScoreDetector(threshold=cfg.get("threshold", 3.5))
    elif algo == AnomalyAlgorithm.IQR:
        detector = IQRDetector(iqr_multiplier=cfg.get("iqr_multiplier", cfg.get("threshold", 1.5)))
    elif algo == AnomalyAlgorithm.ROLLING_STATISTICS:
        detector = RollingStatisticalDetector(
            window_size=cfg.get("window_size", 7),
            threshold=cfg.get("threshold", 3.0),
        )
    elif algo == AnomalyAlgorithm.ISOLATION_FOREST:
        detector = IsolationForestDetector(
            contamination=cfg.get("contamination", 0.05),
            n_estimators=cfg.get("n_estimators", 100),
            random_state=cfg.get("random_seed", 42),
        )
    elif algo == AnomalyAlgorithm.LOCAL_OUTLIER_FACTOR:
        detector = LocalOutlierFactorDetector(
            contamination=cfg.get("contamination", 0.05),
            n_neighbors=cfg.get("n_neighbors", 20),
        )
    elif algo == AnomalyAlgorithm.ONE_CLASS_SVM:
        detector = OneClassSVMDetector(
            contamination=cfg.get("contamination", 0.05),
            kernel=cfg.get("kernel", "rbf"),
        )
    elif algo == AnomalyAlgorithm.DBSCAN:
        detector = DBSCANDetector(
            eps=cfg.get("eps", 0.5),
            min_samples=cfg.get("min_samples", 5),
        )
    elif algo == AnomalyAlgorithm.ENSEMBLE:
        detector = EnsembleDetector(
            contamination=cfg.get("contamination", 0.05),
            vote_threshold=cfg.get("vote_threshold", 0.5),
        )
    else:
        raise ValueError(f"Unknown anomaly detection algorithm: '{algorithm}'")

    is_anomaly, scores, contributions, detector_warnings = detector.fit_predict(X, features)
    all_warnings = clean_warnings + detector_warnings

    return is_anomaly, scores, contributions, all_warnings

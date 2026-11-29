"""
Phase 7: Leakage-Free Scikit-Learn Preprocessing Pipeline

Constructs ColumnTransformer pipelines fitted strictly on training splits.
Handles missing value imputation, scaling, and categorical one-hot encoding.
"""
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def build_preprocessing_pipeline(
    numeric_features: List[str],
    categorical_features: List[str],
) -> ColumnTransformer:
    """
    Builds a composite ColumnTransformer ensuring zero test-set leakage:
    - Numeric features: Median imputation + StandardScaler
    - Categorical features: Most frequent imputation + OneHotEncoder(ignore unknown)
    - Remainder columns: dropped
    """
    transformers = []

    if numeric_features:
        numeric_pipeline = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        transformers.append(("numeric", numeric_pipeline, numeric_features))

    if categorical_features:
        categorical_pipeline = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
            ]
        )
        transformers.append(("categorical", categorical_pipeline, categorical_features))

    return ColumnTransformer(
        transformers=transformers,
        remainder="drop",
        verbose_feature_names_out=False,
    )


def extract_transformed_feature_names(
    preprocessor: ColumnTransformer,
    numeric_features: List[str],
    categorical_features: List[str],
) -> List[str]:
    """
    Extracts the feature names produced by the fitted ColumnTransformer.
    Falls back gracefully if get_feature_names_out is unavailable or fails.
    """
    try:
        names = preprocessor.get_feature_names_out()
        return [str(n) for n in names]
    except Exception:
        pass

    # Fallback manual reconstruction
    out_names: List[str] = list(numeric_features)
    try:
        if categorical_features and "categorical" in preprocessor.named_transformers_:
            cat_pipe = preprocessor.named_transformers_["categorical"]
            if "onehot" in cat_pipe.named_steps:
                onehot = cat_pipe.named_steps["onehot"]
                cat_names = onehot.get_feature_names_out(categorical_features)
                out_names.extend([str(n) for n in cat_names])
    except Exception:
        out_names.extend(categorical_features)

    return out_names

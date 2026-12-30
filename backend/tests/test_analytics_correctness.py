"""Regression tests for calculation, report and export errors found in the system audit."""
import io
import logging
import uuid

import httpx
import numpy as np
import openpyxl
import pandas as pd
import pytest
from sqlalchemy.exc import OperationalError

from app.core.downloads import attachment_headers
from app.core.errors import GENERIC_ERROR, public_error
from app.db.models.dataset import Dataset
from app.services.ai.grounding import ungrounded_numbers
from app.services.ai.providers import GeminiClient, ai_provider_manager
from app.services.dtypes import is_datetime_like, is_identifier, is_text
from app.services.forecasting.evaluator import compute_forecast_metrics
from app.services.ml.trainer import _get_scoring_metric
from app.services.quality_scoring import score_quality
from app.services.reports.csv_generator import _to_csv_bytes, export_anomaly_run_csv, export_forecast_run_csv, export_ml_run_csv
from app.services.reports.data_collector import collect_report_data
from app.services.reports.excel_generator import ExcelReportGenerator
from app.services.reports.pdf_generator import PDFReportGenerator
from tests.test_workflow import register, sales_frame, start, upload


def test_quality_scores_follow_their_formulas():
    df = pd.DataFrame({
        "amount": ["1", "2", "x", "4", "4"], "city": ["Rome", "rome ", "Rome", " ", "Oslo"], "value": [1.0, np.inf, np.nan, 4.0, 4.0],
    })
    q = score_quality(df)
    assert q["missing_cells"] == 2 and q["invalid_values"] == 2 and q["inconsistent_values"] == 1 and q["duplicate_rows"] == 0
    assert q["scores"]["completeness"] == pytest.approx(13 / 15 * 100, abs=0.01)
    assert q["scores"]["validity"] == pytest.approx(11 / 13 * 100, abs=0.01)
    # A single exception in many rows never rounds up to 100%.
    assert score_quality(pd.DataFrame({"a": [None] + [1] * 99_999}))["scores"]["completeness"] < 100
    with pytest.raises(ValueError):
        score_quality(pd.DataFrame())


@pytest.mark.parametrize("name,values,expected", [
    ("humidity", np.linspace(0.1, 9.7, 50), False), ("width", range(50), False), ("order_id", range(50), True), ("orderId", range(50), True),
    ("customerid", range(50), True), ("id", np.linspace(0.1, 9.7, 50), False), ("group_id", [1, 2] * 25, False), ("monkey", range(50), False),
])
def test_identifier_detection(name, values, expected):
    assert is_identifier(pd.Series(values, name=name)) is expected


def test_text_and_date_detection():
    for dtype in (object, "str", "string"):
        assert is_text(pd.Series(["a", "b"], dtype=dtype))
    assert is_datetime_like(pd.Series(["2025-01-01", "2025-02-01"]))
    assert not is_datetime_like(pd.Series(["1", "2"])) and not is_datetime_like(pd.Series(["may", "sat"])) and not is_text(pd.Series([1, 2]))


def test_forecast_metrics_without_data_or_with_zeros():
    empty = compute_forecast_metrics(np.array([]), np.array([]))
    assert empty["rmse"] is None and empty["mape"] is None
    mixed = compute_forecast_metrics(np.array([0.0, 10.0]), np.array([1.0, 11.0]))
    assert mixed["mape"] == 10.0 and mixed["warnings"]
    assert compute_forecast_metrics(np.zeros(3), np.ones(3))["mape"] is None


def test_scoring_metric_fits_the_task():
    assert _get_scoring_metric("classification", "roc_auc", 3) == "roc_auc_ovr"
    assert _get_scoring_metric("classification", "roc_auc", 2) == "roc_auc"
    assert _get_scoring_metric("regression", "rmse") == "neg_root_mean_squared_error"


def test_grounding():
    facts = {"mean": 12.345, "share": 0.25, "rows": 1200}
    assert ungrounded_numbers("1. Mean 12.3 for 1,200 rows, 25% share", facts) == []
    assert ungrounded_numbers("Mean 12.4 and 13 cases", facts) == ["12.4", "13"]


def test_public_error_hides_internals():
    assert public_error(OperationalError("SELECT secret", {}, Exception("password"))) == GENERIC_ERROR
    assert public_error(FileNotFoundError("C:/private/file")) == GENERIC_ERROR
    text = public_error(ValueError("Bad file D:\\data\\x.csv at https://host/?key=abc in column 'a'"))
    assert "data" not in text and "abc" not in text and "column 'a'" in text


def test_csv_and_filename_neutralisation():
    df = pd.DataFrame({"=cmd": ["=1+1", "@x", "-5", "+7.5", "-cmd", "plain"], "n": [-1, 2, 3, 4, 5, 6]})
    text = _to_csv_bytes(df).decode("utf-8-sig").splitlines()
    assert text == ["'=cmd,n", "'=1+1,-1", "'@x,2", "-5,3", "+7.5,4", "'-cmd,5", "plain,6"]
    header = attachment_headers('ev"il\r\nSet-Cookie: a=b/ü.csv')["Content-Disposition"]
    assert "\r" not in header and "\n" not in header and header.count('"') == 2 and header.isascii()


def test_gemini_key_is_not_in_url_or_logs(monkeypatch, caplog):
    import asyncio
    seen = {}

    async def post(self, url, **kwargs):
        seen.update(url=str(url), headers=kwargs.get("headers"), params=kwargs.get("params"))
        raise httpx.ConnectError(f"failed for {url}")

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    monkeypatch.setattr("app.core.config.settings.AI_MAX_RETRIES", 0)
    monkeypatch.setattr(ai_provider_manager, "gemini_client", GeminiClient(api_key="top-secret-key"))
    with caplog.at_level(logging.DEBUG):
        asyncio.run(ai_provider_manager.generate("hello", preferred_provider="gemini"))
    assert seen["headers"]["x-goog-api-key"] == "top-secret-key" and "top-secret-key" not in seen["url"] and not seen["params"]
    assert "top-secret-key" not in caplog.text


def test_reports_contain_the_real_model_anomaly_and_forecast_results(client, db_session):
    """These sections crashed or were empty because the code read columns that do not exist."""
    user = register(client, "rita")
    df = sales_frame()
    df["region"] = df["region"].replace("North", "=HYPERLINK(1)")
    dataset_id = upload(client, user, df)
    url = start(client, user, dataset_id, target_column="sales", cv_folds=3, forecast={"timestamp_column": "day", "target_column": "visitors", "horizon": 5})
    summary = client.get(f"{url}/summary").json()["summary"]
    dataset = db_session.get(Dataset, uuid.UUID(dataset_id))
    data = collect_report_data(db_session, dataset.workspace_id, dataset.id)

    best = data.ml_summary["best_model"]
    selected = next(m for m in summary["machine_learning"]["models"] if m["selected"])
    assert best["algorithm"] == selected["algorithm"] and best["primary_metric_value"] == selected["cv_score"] and best["feature_importances"]
    assert data.anomaly_summary["anomaly_count"] == summary["anomalies"]["count"] and data.anomaly_summary["top_anomalies"][0]["details"]
    kinds = [p["point_type"] for p in data.forecast_summary["predictions_sample"]]
    assert kinds.count("forecast") == 5 and kinds.count("historical") == 30
    assert data.quality["validity_score"] == 100 and data.quality["completeness_score"] < 100 and data.quality["uniqueness_score"] < 100

    assert PDFReportGenerator("T", "custom", data).generate().startswith(b"%PDF")
    book = openpyxl.load_workbook(io.BytesIO(ExcelReportGenerator("T", "custom", data).generate()))
    assert {"Machine Learning", "Anomaly Detection", "Forecasting Results"} <= set(book.sheetnames)
    assert not [c for ws in book for row in ws.iter_rows() for c in row if c.data_type == "f"]

    run_id = uuid.UUID(data.ml_summary["run_id"])
    models = pd.read_csv(io.BytesIO(export_ml_run_csv(db_session, run_id)))
    assert models["is_recommended"].sum() == 1 and "test_rmse" in models
    anomalies = pd.read_csv(io.BytesIO(export_anomaly_run_csv(db_session, uuid.UUID(data.anomaly_summary["run_id"]))))
    assert len(anomalies) == data.anomaly_summary["anomaly_count"]
    forecast = pd.read_csv(io.BytesIO(export_forecast_run_csv(db_session, uuid.UUID(data.forecast_summary["run_id"]))))
    assert forecast["forecast_value"].notna().sum() >= 5

    created = client.post(f"/api/v1/workspaces/{user['workspace_id']}/reports", headers=user["headers"], json={
        "title": "All", "report_type": "custom", "output_format": "pdf", "dataset_id": dataset_id,
    })
    assert created.status_code in (200, 201), created.text
    path = f"/api/v1/workspaces/{user['workspace_id']}/reports/{created.json()['id']}"
    assert client.post(f"{path}/generate", headers=user["headers"], json={}).status_code in (200, 202)
    report = client.get(path).json()
    assert report["status"] == "completed", report["error_message"]

"""End-to-end tests of the 12-phase workflow and its executive summary, through the API."""
import io
import os
import uuid
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.db.models.ai import AIExecutiveSummary
from app.db.models.anomaly import AnomalyDetectionRun
from app.db.models.audit_event import AuditEvent
from app.db.models.dataset import Dataset
from app.db.models.membership import Membership, MembershipRole
from app.db.models.workflow import PhaseStatus, WorkflowExecution, WorkflowPhase, WorkflowStatus
from app.services.ai.providers import AIProviderResponse, ai_provider_manager
from app.services.storage import get_storage_service
from app.services.workflow import phases as phase_module
from app.services.workflow import exports, runner
from app.services.workflow.phases import PhaseError, clean_frame

PASSWORD = "Lakehouse-River-42"
ALL = [spec.phase for spec in runner.PHASES]


def sales_frame(rows=120):
    rng = np.random.default_rng(7)
    humidity = rng.uniform(20, 80, rows)
    visitors = rng.integers(50, 300, rows)
    df = pd.DataFrame({
        "order_id": np.arange(1, rows + 1),
        "day": pd.date_range("2025-01-01", periods=rows).strftime("%Y-%m-%d"),
        "region": rng.choice(["North", "South", "West"], rows),
        "humidity": humidity.round(3),
        "visitors": visitors,
    })
    df["sales"] = (3 * visitors - 2 * humidity + rng.normal(0, 15, rows)).round(2)
    df.loc[[3, 9, 27], "humidity"] = np.nan
    df.loc[5, "region"] = "  North "
    df.loc[6, "region"] = ""
    return pd.concat([df, df.iloc[[10, 11]]], ignore_index=True)


def register(client, name):
    client.cookies.clear()
    response = client.post("/api/v1/auth/register", json={
        "full_name": name.title() + " Tester", "email": f"{name}-{uuid.uuid4().hex[:8]}@example.com", "password": PASSWORD, "workspace_name": f"{name} Org",
    })
    assert response.status_code == 201, response.text
    data = response.json()
    return {
        "email": data["user"]["email"], "user_id": data["user"]["id"], "workspace_id": data["workspaces"][0]["id"],
        "headers": {settings.CSRF_HEADER_NAME: response.cookies[settings.CSRF_COOKIE_NAME]},
    }


def login(client, user):
    client.cookies.clear()
    response = client.post("/api/v1/auth/login", json={"email": user["email"], "password": PASSWORD})
    assert response.status_code == 200
    user["headers"] = {settings.CSRF_HEADER_NAME: response.cookies[settings.CSRF_COOKIE_NAME]}


def upload(client, user, df, name="sales.csv"):
    response = client.post(
        "/api/v1/datasets", headers=user["headers"], data={"workspace_id": user["workspace_id"], "name": "Sales"},
        files={"file": (name, df.to_csv(index=False).encode(), "text/csv")},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def start(client, user, dataset_id, **config):
    response = client.post(f"/api/v1/datasets/{dataset_id}/workflow/executions", headers=user["headers"], json=config)
    assert response.status_code == 202, response.text
    return f"/api/v1/datasets/{dataset_id}/workflow/executions/{response.json()['id']}"


def states(client, url):
    body = client.get(url).json()
    return body, {p["phase"]: p for p in body["phases"]}


@pytest.fixture
def user(client):
    return register(client, "alice")


@pytest.fixture
def fast_phases(monkeypatch):
    """Replace the slow model phases by quick ones, for tests about states and permissions."""
    def quick(ctx):
        outcome = phase_module.PhaseOutcome(refs={"ran": True}, section={})
        outcome.check("Quick", True, "Replaced in this test.")
        return outcome

    # Drawing charts is slow and covered by the complete runs.
    monkeypatch.setattr(exports, "summary_charts", lambda payload: [])
    calls = []

    def recording(name, function):
        def run(ctx):
            calls.append(name)
            return function(ctx)
        return run

    for name in list(runner.FUNCTIONS):
        function = runner.FUNCTIONS[name]
        if name in (WorkflowPhase.STATISTICS, WorkflowPhase.ANOMALY_DETECTION):
            def function(ctx, _name=name):
                raise phase_module.SkipPhase("Not part of this test.")
        monkeypatch.setitem(runner.FUNCTIONS, name, recording(name, function))
    return calls


def test_complete_run_creates_a_correct_summary_and_exports(client, user, db_session):
    df = sales_frame()
    dataset_id = upload(client, user, df)
    options = client.get(f"/api/v1/datasets/{dataset_id}/workflow/options").json()
    assert "sales" in [t["column"] for t in options["targets"]]
    assert options["date_columns"] == ["day"] and options["suggested_frequency"] == "D"

    url = start(client, user, dataset_id, target_column="sales", cv_folds=3,
                forecast={"timestamp_column": "day", "target_column": "visitors", "horizon": 7})
    body, phases = states(client, url)
    problems = {k: (p["error_message"], [c for c in p["checks"] if c["blocking"] and not c["passed"]]) for k, p in phases.items() if p["status"] != "passed"}
    assert problems == {} and body["status"] == "completed" and body["summary_available"]
    assert list(phases) == ALL
    for p in phases.values():
        assert p["attempt"] == 1 and p["checks"] and p["started_at"] <= p["completed_at"]

    result = client.get(f"{url}/summary").json()
    assert result["available"] and result["blocking"] == []
    s = result["summary"]

    # Every figure is recalculated here from the uploaded data.
    before = s["quality"]["before"]
    assert (s["dataset"]["rows"], s["dataset"]["columns"]) == (122, 6)
    missing = 4 + int(df.iloc[[10, 11]].isna().sum().sum())
    assert before["missing_cells"] == missing and before["duplicate_rows"] == 2
    assert before["scores"]["completeness"] == pytest.approx((1 - missing / (122 * 6)) * 100, abs=0.011)
    assert before["scores"]["overall"] == pytest.approx(np.mean([before["scores"][k] for k in ("completeness", "uniqueness", "validity", "consistency")]), abs=0.01)
    assert (s["cleaning"]["rows_before"], s["cleaning"]["rows_after"]) == (122, 120)
    cleaned = df.drop_duplicates()
    sales = next(r for r in s["statistics"]["descriptive"] if r["column"] == "sales")
    assert sales["mean"] == pytest.approx(cleaned["sales"].mean(), rel=1e-5)
    assert sales["std"] == pytest.approx(cleaned["sales"].std(), rel=1e-5)
    assert sales["p25"] == pytest.approx(cleaned["sales"].quantile(0.25), rel=1e-4)
    top = s["statistics"]["correlations"][0]
    assert {top["column_1"], top["column_2"]} == {"visitors", "sales"}
    assert top["r"] == pytest.approx(cleaned["visitors"].corr(cleaned["sales"]), abs=1e-4)
    assert "order_id" not in [r["column"] for r in s["statistics"]["descriptive"]]

    assert "humidity" in s["features"]["numeric"] and "order_id" in s["features"]["excluded"]
    e = s["evaluation"]
    assert e["task_type"] == "regression" and set(e["metrics"]) == {"mae", "mse", "rmse", "r2", "mape"}
    assert "confusion_matrix" not in e and e["metrics"]["r2"] > 0.8 and e["test_rows"] == 24
    selected = [m for m in s["machine_learning"]["models"] if m["selected"]]
    assert len(selected) == 1 and selected[0]["cv_score"] == max(m["cv_score"] for m in s["machine_learning"]["models"])
    a = s["anomalies"]
    assert a["checked"] == 120 and sum(a["severity"].values()) == a["count"]
    f = s["forecast"]
    assert len(f["forecast"]) == 7 and f["forecast"][0]["date"][:10] == "2025-05-01" and f["observed"][-1]["date"][:10] == "2025-04-30"
    assert all(r["lower"] <= r["value"] <= r["upper"] for r in f["forecast"])
    assert s["dataset"]["date_ranges"] == [{"column": "day", "start": "2025-01-01T00:00:00", "end": "2025-04-30T00:00:00"}]
    assert s["dataset"]["column_kinds"] == {"numeric": 4, "text": 1, "date": 1, "boolean": 0}
    assert s["execution"]["id"] == body["id"] and s["execution"]["dataset_id"] == dataset_id
    assert [p["label"] for p in s["phases"]][0] == "Data ingestion" and s["skipped"] == []
    assert s["recommendations"]["data_quality"] and s["limitations"]

    # The engines ran on the cleaned data, not on the upload.
    run = db_session.scalars(select(AnomalyDetectionRun)).one()
    assert run.total_observations == 120

    pdf = client.get(f"{url}/summary/export", params={"format": "pdf"})
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-") and "attachment" in pdf.headers["content-disposition"]
    xlsx = client.get(f"{url}/summary/export", params={"format": "xlsx"})
    book = openpyxl.load_workbook(io.BytesIO(xlsx.content))
    if folder := os.environ.get("KEEP_EXPORTS"):
        Path(folder, "summary.pdf").write_bytes(pdf.content)
    cells = {r[0]: r[1] for r in book["Summary"].iter_rows(max_col=2, values_only=True) if r[0]}
    assert cells["Rows"] == 122 and cells["Data quality score (%)"] == before["scores"]["overall"]
    assert len(book["Charts"]._images) >= 10
    values = [r[1] for r in book["Forecasting"].iter_rows(values_only=True)]
    assert any(isinstance(v, float) and v == pytest.approx(f["forecast"][-1]["value"], rel=1e-9) for v in values)
    actions = [e.action for e in db_session.scalars(select(AuditEvent)) if e.action.startswith("workflow.")]
    assert sorted(set(actions)) == ["workflow.completed", "workflow.started", "workflow.summary_exported"]


def test_classification_summary_has_only_classification_metrics(client, user):
    rng = np.random.default_rng(1)
    x = rng.normal(size=150)
    df = pd.DataFrame({"x": x, "noise": rng.normal(size=150), "won": np.where(x + rng.normal(0, 0.4, 150) > 0, "yes", "no")})
    url = start(client, user, upload(client, user, df), target_column="won", cv_folds=3)
    summary = client.get(f"{url}/summary").json()["summary"]
    e = summary["evaluation"]
    assert set(e["metrics"]) == {"accuracy", "precision_macro", "recall_macro", "f1_macro", "roc_auc"} and "actual_vs_predicted" not in e
    matrix = np.array(e["confusion_matrix"])
    assert matrix.sum() == e["test_rows"] == 30
    assert np.trace(matrix) / 30 == pytest.approx(e["metrics"]["accuracy"], abs=1e-3)
    assert e["better_than_baseline"] and 0.5 < e["metrics"]["roc_auc"] <= 1
    assert [s["phase"] for s in summary["skipped"]] == ["forecasting"] and summary["forecast"] is None


def test_failed_phase_blocks_summary_until_it_is_retried(client, user, db_session, monkeypatch):
    dataset_id = upload(client, user, sales_frame())
    original = runner.FUNCTIONS[WorkflowPhase.ANOMALY_DETECTION]

    def broken(ctx):
        raise PhaseError("The detector could not be started.")

    monkeypatch.setitem(runner.FUNCTIONS, WorkflowPhase.ANOMALY_DETECTION, broken)
    url = start(client, user, dataset_id)
    body, phases = states(client, url)
    assert body["status"] == "failed" and not body["summary_available"]
    assert phases["anomaly_detection"]["status"] == "failed" and phases["anomaly_detection"]["can_retry"]
    assert phases["statistics"]["status"] == "passed"
    assert phases["ai_insights"]["status"] == phases["report"]["status"] == "not_started"
    result = client.get(f"{url}/summary").json()
    assert not result["available"] and result["summary"] is None
    first = result["blocking"][0]
    assert first["phase"] == "anomaly_detection" and "could not be started" in first["message"] and first["action"]
    assert client.get(f"{url}/summary/export").status_code == 409
    assert db_session.scalars(select(AIExecutiveSummary)).all() == []

    assert client.post(f"{url}/phases/report/retry", headers=user["headers"]).status_code == 422
    monkeypatch.setitem(runner.FUNCTIONS, WorkflowPhase.ANOMALY_DETECTION, original)
    finished = phases["statistics"]["completed_at"]
    assert client.post(f"{url}/phases/anomaly_detection/retry", headers=user["headers"]).status_code == 202
    body, phases = states(client, url)
    assert body["status"] == "completed" and client.get(f"{url}/summary").json()["available"]
    assert phases["anomaly_detection"]["attempt"] == 2
    assert phases["statistics"]["attempt"] == 1 and phases["statistics"]["completed_at"] == finished
    reasons = {p: phases[p]["skip_reason"] for p in ("feature_engineering", "machine_learning", "model_evaluation", "forecasting")}
    assert all(reasons.values()) and all(phases[p]["status"] == "skipped" and not phases[p]["required"] for p in reasons)


def test_failed_check_and_empty_result_fail_the_phase(client, user, monkeypatch):
    dataset_id = upload(client, user, sales_frame())

    def wrong(ctx):
        outcome = phase_module.PhaseOutcome()
        outcome.check("Totals agree", False, "10 is not 12.")
        return outcome

    monkeypatch.setitem(runner.FUNCTIONS, WorkflowPhase.VALIDATION, wrong)
    body, phases = states(client, start(client, user, dataset_id))
    assert phases["validation"]["status"] == "failed" and "10 is not 12" in phases["validation"]["error_message"]
    assert phases["cleaning"]["status"] == "not_started"
    monkeypatch.setitem(runner.FUNCTIONS, WorkflowPhase.VALIDATION, lambda ctx: phase_module.PhaseOutcome())
    _, phases = states(client, start(client, user, dataset_id))
    assert phases["validation"]["status"] == "failed"


def test_internal_errors_are_not_shown(client, user, monkeypatch):
    dataset_id = upload(client, user, sales_frame())

    def crash(ctx):
        ctx.db.execute(select(Dataset.id).where(Dataset.id == "not-a-uuid"))

    monkeypatch.setitem(runner.FUNCTIONS, WorkflowPhase.EDA, crash)
    _, phases = states(client, start(client, user, dataset_id))
    message = phases["eda"]["error_message"]
    assert phases["eda"]["status"] == "failed" and "internal error" in message and "SELECT" not in message
    assert phases["statistics"]["status"] == "passed"


def test_retrying_an_upstream_phase_repeats_everything_built_on_it(client, user, db_session, fast_phases):
    url = start(client, user, upload(client, user, sales_frame()))
    assert states(client, url)[0]["status"] == "completed"
    old = db_session.scalars(select(AIExecutiveSummary.id)).one()
    fast_phases.clear()
    assert client.post(f"{url}/phases/cleaning/retry", headers=user["headers"]).status_code == 202
    assert fast_phases == ALL[ALL.index("cleaning"):]
    assert states(client, url)[1]["validation"]["attempt"] == 1
    db_session.expire_all()
    assert db_session.scalars(select(AIExecutiveSummary.id)).one() != old
    fast_phases.clear()
    client.post(f"{url}/phases/eda/retry", headers=user["headers"])
    assert fast_phases == ["eda", "ai_insights", "report"]


def test_results_are_outdated_after_the_dataset_changes(client, user, db_session, fast_phases):
    dataset_id = upload(client, user, sales_frame())
    url = start(client, user, dataset_id)
    assert client.get(f"{url}/summary").json()["available"]
    dataset = db_session.get(Dataset, uuid.UUID(dataset_id))
    dataset.active_version += 1
    db_session.commit()
    body, _ = states(client, url)
    assert not body["is_current"] and not body["summary_available"] and not any(p["can_retry"] for p in body["phases"])
    result = client.get(f"{url}/summary").json()
    assert not result["available"] and "outdated" in result["reason"]
    assert client.get(f"{url}/summary/export").status_code == 409
    assert client.post(f"{url}/phases/eda/retry", headers=user["headers"]).status_code == 409


def test_changed_data_file_is_detected(client, user, db_session, fast_phases):
    dataset_id = upload(client, user, sales_frame())
    url = start(client, user, dataset_id)
    dataset = db_session.get(Dataset, uuid.UUID(dataset_id))
    path = get_storage_service().get_local_path(phase_module.get_analysis_artifact(dataset).storage_key)
    pd.read_parquet(path).head(50).to_parquet(path)
    assert not client.get(f"{url}/summary").json()["available"]
    _, phases = states(client, start(client, user, dataset_id))
    assert phases["ingestion"]["status"] == "failed" and "Row count" in phases["ingestion"]["error_message"]


def test_damaged_report_file_is_not_served(client, user, fast_phases, db_session):
    url = start(client, user, upload(client, user, sales_frame()))
    db_session.expire_all()  # the run wrote its results through its own session
    execution = db_session.scalars(select(WorkflowExecution)).one()
    report = next(p for p in execution.phases if p.phase == "report")
    assert report.status == PhaseStatus.PASSED, [(p.phase, p.status, p.error_message, p.validation_results) for p in execution.phases]
    get_storage_service().get_local_path(report.output_refs["refs"]["files"]["pdf"]["storage_key"]).write_bytes(b"%PDF-other")
    assert client.get(f"{url}/summary/export", params={"format": "pdf"}).status_code == 409
    assert client.get(f"{url}/summary/export", params={"format": "xlsx"}).status_code == 200


def test_only_one_run_at_a_time_and_interrupted_runs_recover(client, user, db_session, fast_phases):
    dataset_id = upload(client, user, sales_frame())
    url = start(client, user, dataset_id)
    execution = db_session.scalars(select(WorkflowExecution)).one()
    execution.status = WorkflowStatus.RUNNING
    row = next(p for p in execution.phases if p.phase == "eda")
    row.status = PhaseStatus.IN_PROGRESS
    db_session.commit()
    post = lambda path: client.post(path, headers=user["headers"], json={})  # noqa: E731
    base = f"/api/v1/datasets/{dataset_id}/workflow/executions"
    assert post(base).status_code == 409 and post(f"{url}/phases/eda/retry").status_code == 409

    from datetime import timedelta
    old = timedelta(minutes=settings.WORKFLOW_STALE_MINUTES + 1)
    execution.created_at -= old
    execution.started_at -= old
    for p in execution.phases:
        p.started_at, p.completed_at = p.started_at - old, p.completed_at - old
    db_session.commit()
    body, phases = states(client, url)
    assert body["status"] == "failed" and "interrupted" in phases["eda"]["error_message"]
    assert post(f"{url}/phases/eda/retry").status_code == 202
    assert states(client, url)[0]["status"] == "completed"


def test_other_tenants_get_404_and_viewers_cannot_run(client, user, db_session, fast_phases):
    dataset_id = upload(client, user, sales_frame())
    url = start(client, user, dataset_id)
    base = f"/api/v1/datasets/{dataset_id}/workflow"
    reads = [f"{base}/options", f"{base}/executions", url, f"{url}/summary", f"{url}/summary/export"]
    writes = [f"{base}/executions", f"{url}/phases/eda/retry"]

    other = register(client, "mallory")
    own = upload(client, other, sales_frame())
    assert [client.get(u).status_code for u in reads] == [404] * 5
    assert [client.post(u, headers=other["headers"], json={}).status_code for u in writes] == [404] * 2
    # A run of another tenant cannot be reached through an own dataset either.
    assert client.get(url.replace(dataset_id, own)).status_code == 404
    assert client.get(url.replace(dataset_id, own) + "/summary/export").status_code == 404

    db_session.add(Membership(workspace_id=uuid.UUID(user["workspace_id"]), user_id=uuid.UUID(other["user_id"]), role=MembershipRole.VIEWER))
    db_session.commit()
    assert [client.get(u).status_code for u in reads] == [200] * 5
    assert [client.post(u, headers=other["headers"], json={}).status_code for u in writes] == [403] * 2
    assert client.post(writes[0], json={}).status_code == 403  # no CSRF token

    client.cookies.clear()
    assert [client.get(u).status_code for u in reads] == [401] * 5
    login(client, user)
    assert client.get(url).status_code == 200


def test_wrong_columns_are_rejected_before_anything_runs(client, user, db_session):
    dataset_id = upload(client, user, sales_frame())
    base = f"/api/v1/datasets/{dataset_id}/workflow/executions"
    for config in (
        {"target_column": "missing"}, {"target_column": "order_id"}, {"contamination": 0.9}, {"unknown": 1},
        {"forecast": {"timestamp_column": "region", "target_column": "sales"}}, {"forecast": {"timestamp_column": "day", "target_column": "region"}},
    ):
        assert client.post(base, headers=user["headers"], json=config).status_code == 422, config
    assert db_session.scalars(select(WorkflowExecution)).all() == []


def test_ai_text_is_used_only_when_its_numbers_are_grounded(client, user, monkeypatch, fast_phases):
    replies = []

    async def generate(prompt, **kwargs):
        import json
        count = prompt.count('"title"')
        replies.append(count)
        return AIProviderResponse(
            content=json.dumps({"details": ["Plain wording without figures."] + ["This will raise profit by 9999 percent."] * (count - 1)}),
            provider="gemini", model="test-model",
        )

    monkeypatch.setattr(ai_provider_manager, "generate", generate)
    monkeypatch.setattr(ai_provider_manager, "get_provider_status", lambda: {"providers": {"gemini": {"configured": True}}})
    insights = client.get(start(client, user, upload(client, user, sales_frame())) + "/summary").json()["summary"]["insights"]
    assert len(replies) == 1 and replies[0] >= 2
    assert insights["items"][0]["details"] == "Plain wording without figures." and insights["items"][0]["provider"] == "gemini"
    assert all("9999" not in i["details"] and i["provider"] == "programmatic" for i in insights["items"][1:])


def test_clean_frame_steps():
    df = pd.DataFrame({
        "text": [" a", "b", "", "b", "b"], "day": ["2025-01-01", "2025-01-02", None, "2025-01-02", "2025-01-02"],
        "number": [1.0, 2.0, np.inf, 2.0, 2.0], "empty": [None] * 5, "code": ["007", "008", "009", "008", "008"],
    })
    original = df.copy()
    cleaned, steps = clean_frame(df)
    pd.testing.assert_frame_equal(df, original)
    assert {s["operation"]: s["count"] for s in steps} == {
        "Remove junk rows": 0, "Trim text": 1, "Blank text to missing": 1, "Infinite numbers to missing": 1, "Text to number": 0, "Text to date": 1,
        "Placeholders to missing": 0, "Unreadable values to missing": 0, "Drop empty columns": 1, "Remove duplicate rows": 2,
    }
    assert list(cleaned.columns) == ["text", "day", "number", "code"] and len(cleaned) == 3
    assert cleaned["text"].tolist()[:2] == ["a", "b"] and cleaned["text"].isna().sum() == 1
    assert pd.api.types.is_datetime64_any_dtype(cleaned["day"]) and cleaned["code"].tolist() == ["007", "008", "009"]


def trade_frame(rows=150):
    """Shaped like a real upload that failed: one stray row makes every column text, dates are day first."""
    rng = np.random.default_rng(3)
    days = pd.date_range("2021-01-01", periods=rows)
    value = (rng.normal(500, 40, rows).round() * 1_000_000).astype(int)
    df = pd.DataFrame({
        "Direction": rng.choice(["Exports", "Imports"], rows),
        "Date": [f"{d.day}/{d.month}/{d.year}" for d in days],
        "Weekday": days.day_name(),
        "Value": [str(v) for v in value],
        "Cumulative": [f"${v:,}" for v in value.cumsum()],
    })
    df.loc[20, "Value"], df.loc[21, "Value"] = "N/A", "see note"
    junk = pd.DataFrame([["Exports"] * 5], columns=df.columns)
    return pd.concat([junk, df, pd.DataFrame([df.columns.tolist()], columns=df.columns)], ignore_index=True), value


def test_file_with_junk_rows_and_text_numbers_completes(client, user):
    df, value = trade_frame()
    dataset_id = upload(client, user, df)
    options = client.get(f"/api/v1/datasets/{dataset_id}/workflow/options").json()
    assert options["date_columns"] == ["date"] and {"value", "cumulative"} <= set(options["value_columns"])
    url = start(client, user, dataset_id, forecast={"timestamp_column": "date", "target_column": "cumulative", "horizon": 7})
    body, phases = states(client, url)
    assert body["status"] == "completed", {name: p["error_message"] for name, p in phases.items() if p["error_message"]}

    summary = client.get(url + "/summary").json()["summary"]
    steps = {step["operation"]: step for step in summary["cleaning"]["steps"]}
    assert steps["Remove junk rows"]["count"] == 2 and summary["cleaning"]["rows_after"] == 150
    assert steps["Text to number"]["count"] == 2 and steps["Text to date"]["count"] == 1
    assert steps["Placeholders to missing"]["count"] == 1
    assert steps["Unreadable values to missing"]["count"] == 1 and "value (1)" in steps["Unreadable values to missing"]["detail"]
    assert any("could not be read" in item for item in summary["limitations"])
    described = {d["column"]: d for d in summary["statistics"]["descriptive"]}
    assert described["value"]["count"] == 148
    assert described["value"]["mean"] == pytest.approx(np.delete(value, [20, 21]).mean())
    assert summary["anomalies"] is not None


def test_anomaly_detection_runs_before_machine_learning():
    assert ALL.index("anomaly_detection") < ALL.index("feature_engineering") < ALL.index("machine_learning")
    keys = [key for key, _ in exports.SECTIONS]
    assert keys.index("anomalies") < keys.index("ml")
    done = set()
    for spec in runner.PHASES:
        assert set(spec.needs) <= done
        done.add(spec.phase)

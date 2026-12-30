"""Quality scores in dataset responses, and the list of background runs."""
from tests.test_workflow import register, sales_frame, start, upload


def test_quality_score_is_absent_until_checked(client):
    user = register(client, "score")
    dataset_id = upload(client, user, sales_frame())
    url = f"/api/v1/datasets?workspace_id={user['workspace_id']}"
    assert client.get(url).json()["items"][0]["quality_score"] is None

    checked = client.post(f"/api/v1/datasets/{dataset_id}/quality/checks", json={}, headers=user["headers"])
    assert checked.status_code == 200, checked.text
    overall = checked.json()["quality"]["scores"]["overall"]
    assert 0 < overall <= 100
    assert client.get(url).json()["items"][0]["quality_score"] == overall
    assert client.get(f"/api/v1/datasets/{dataset_id}").json()["quality_score"] == overall


def test_jobs_list_runs_of_own_workspace_only(client):
    owner = register(client, "jobowner")
    dataset_id = upload(client, owner, sales_frame())
    jobs_url = f"/api/v1/jobs?workspace_id={owner['workspace_id']}"
    assert client.get(jobs_url).json() == {"items": []}
    scan = client.post(
        f"/api/v1/datasets/{dataset_id}/anomaly-detection/run",
        json={"algorithm": "isolation_forest", "run_async": False}, headers=owner["headers"],
    )
    assert scan.status_code in (200, 201, 202), scan.text
    jobs = client.get(jobs_url).json()["items"]
    assert [(j["kind"], j["status"], j["dataset_id"]) for j in jobs] == [("anomaly_detection", "completed", str(dataset_id))]
    assert jobs[0]["duration_seconds"] >= 0

    register(client, "jobother")
    assert client.get(jobs_url).status_code == 404
    assert client.get("/api/v1/jobs").json() == {"items": []}

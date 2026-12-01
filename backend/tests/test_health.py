from fastapi.testclient import TestClient

from app.main import app


def test_root_endpoint() -> None:
    response = TestClient(app).get("/")
    assert response.status_code == 200
    assert response.json()["service"] == "WorkPilot AI"


def test_health_endpoint_reports_dependency_state() -> None:
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] in {"ok", "degraded"}
    assert set(payload["dependencies"]) == {"mysql", "redis", "minio", "qdrant"}

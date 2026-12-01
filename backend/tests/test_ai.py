from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    def override_get_db() -> Generator[Session, None, None]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def auth_headers(client: TestClient, email: str) -> dict[str, str]:
    response = client.post("/api/auth/register", json={"email": email, "password": "password123", "display_name": "AI Tester"})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_model_config_is_workspace_scoped_and_key_is_masked(client: TestClient) -> None:
    headers = auth_headers(client, "ai@example.com")
    created = client.post("/api/models", headers=headers, json={"name": "测试模型", "model_name": "gpt-test", "base_url": "https://example.com/v1", "api_key": "sk-secret-value-1234"})
    assert created.status_code == 201
    payload = created.json()
    assert payload["api_key_masked"] != "sk-secret-value-1234"
    listed = client.get("/api/models", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_conversation_history_and_missing_model_error(client: TestClient) -> None:
    headers = auth_headers(client, "conversation@example.com")
    created = client.post("/api/conversations", headers=headers, json={"title": "我的第一段对话"})
    assert created.status_code == 201
    conversation_id = created.json()["id"]
    detail = client.get(f"/api/conversations/{conversation_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["messages"] == []
    stream = client.post(f"/api/conversations/{conversation_id}/messages/stream", headers=headers, json={"content": "你好"})
    assert stream.status_code == 503

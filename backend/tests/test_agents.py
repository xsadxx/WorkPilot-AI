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
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    def override() -> Generator[Session, None, None]:
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def test_agent_tools_and_versioning(client: TestClient) -> None:
    auth = client.post("/api/auth/register", json={"email": "agent@example.com", "password": "password123", "display_name": "Agent"}).json()
    headers = {"Authorization": f"Bearer {auth['access_token']}"}
    tools = client.get("/api/tools", headers=headers)
    assert tools.status_code == 200
    assert {item["name"] for item in tools.json()} == {"calculator", "time_query"}
    created = client.post("/api/agents", headers=headers, json={"name": "计算助手", "description": "safe", "system_prompt": "你是助手", "tools": ["calculator"]})
    assert created.status_code == 201
    agent = created.json()
    assert agent["version"] == 1
    run = client.post(f"/api/agents/{agent['id']}/execute", headers=headers, json={"input_text": "2+3*4", "tool_name": "calculator", "tool_arguments": {"expression": "2+3*4"}})
    assert run.status_code == 200
    assert "14.0" in run.json()["output_text"]
    updated = client.patch(f"/api/agents/{agent['id']}", headers=headers, json={"name": "计算助手 v2", "description": "safe", "system_prompt": "你是助手", "tools": ["calculator", "time_query"]})
    assert updated.status_code == 200
    assert updated.json()["version"] == 2


def test_agent_rejects_unbound_tool_and_requires_model(client: TestClient) -> None:
    auth = client.post("/api/auth/register", json={"email": "agent2@example.com", "password": "password123", "display_name": "Agent"}).json()
    headers = {"Authorization": f"Bearer {auth['access_token']}"}
    created = client.post("/api/agents", headers=headers, json={"name": "空助手", "description": "", "system_prompt": "你是助手", "tools": []}).json()
    blocked = client.post(f"/api/agents/{created['id']}/execute", headers=headers, json={"input_text": "hello", "tool_name": "calculator", "tool_arguments": {"expression": "1+1"}})
    assert blocked.status_code == 400
    assert "未绑定" in blocked.json()["detail"]
    no_model = client.post(f"/api/agents/{created['id']}/execute", headers=headers, json={"input_text": "hello"})
    assert no_model.status_code == 503


def test_agent_conversations_are_persisted_and_user_scoped(client: TestClient) -> None:
    first = client.post("/api/auth/register", json={"email": "conversation-agent@example.com", "password": "password123", "display_name": "Conversation Agent"}).json()
    first_headers = {"Authorization": f"Bearer {first['access_token']}"}
    agent = client.post(
        "/api/agents",
        headers=first_headers,
        json={"name": "对话助手", "description": "", "system_prompt": "你是助手", "tools": []},
    ).json()

    created = client.post(f"/api/agents/{agent['id']}/conversations", headers=first_headers, json={"title": "新对话"})
    assert created.status_code == 201
    conversation = created.json()
    listed = client.get(f"/api/agents/{agent['id']}/conversations", headers=first_headers)
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == conversation["id"]

    detail = client.get(f"/api/agents/{agent['id']}/conversations/{conversation['id']}", headers=first_headers)
    assert detail.status_code == 200
    assert detail.json()["messages"] == []

    second = client.post("/api/auth/register", json={"email": "other-agent@example.com", "password": "password123", "display_name": "Other Agent"}).json()
    second_headers = {"Authorization": f"Bearer {second['access_token']}"}
    forbidden = client.get(f"/api/agents/{agent['id']}/conversations/{conversation['id']}", headers=second_headers)
    assert forbidden.status_code == 404

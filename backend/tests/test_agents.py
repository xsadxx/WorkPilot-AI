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
    assert {item["name"] for item in tools.json()} == {"calculator", "time_query", "weather_nationwide"}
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
    time_run = client.post(f"/api/agents/{agent['id']}/execute", headers=headers, json={"input_text": "现在几点", "tool_name": "time_query", "tool_arguments": {}})
    assert time_run.status_code == 200
    assert '"timezone": "Asia/Shanghai"' in time_run.json()["output_text"]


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


def test_nationwide_weather_tool_returns_all_regions(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            payload = {"timezone": "Asia/Shanghai", "current": {"time": "2026-12-01T22:08", "temperature_2m": 8, "relative_humidity_2m": 40, "weather_code": 0, "wind_speed_10m": 4}, "current_units": {"temperature_2m": "°C", "relative_humidity_2m": "%", "wind_speed_10m": "km/h"}}
            return [payload] * 34

    monkeypatch.setattr("app.tools.registry.httpx.get", lambda *args, **kwargs: FakeResponse())
    auth = client.post("/api/auth/register", json={"email": "nationwide@example.com", "password": "password123", "display_name": "Nationwide"}).json()
    headers = {"Authorization": f"Bearer {auth['access_token']}"}
    created = client.post("/api/agents", headers=headers, json={"name": "全国天气助手", "description": "", "system_prompt": "你是天气助手", "tools": ["weather_nationwide"]}).json()
    result = client.post(f"/api/agents/{created['id']}/execute", headers=headers, json={"input_text": "全国天气", "tool_name": "weather_nationwide", "tool_arguments": {}})

    assert result.status_code == 200
    assert '"count": 34' in result.json()["output_text"]
    assert '"successful": 34' in result.json()["output_text"]


def test_agent_conversation_directly_returns_time_and_weather(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"timezone": "Asia/Shanghai", "current": {"time": "2026-12-01T22:08", "temperature_2m": 20, "relative_humidity_2m": 60, "weather_code": 0, "wind_speed_10m": 3}, "current_units": {"temperature_2m": "°C", "relative_humidity_2m": "%", "wind_speed_10m": "km/h"}}

    monkeypatch.setattr("app.tools.registry.httpx.get", lambda *args, **kwargs: FakeResponse())
    auth = client.post("/api/auth/register", json={"email": "direct-tools@example.com", "password": "password123", "display_name": "Direct Tools"}).json()
    headers = {"Authorization": f"Bearer {auth['access_token']}"}
    created = client.post(f"/api/agents", headers=headers, json={"name": "实时助手", "description": "", "system_prompt": "你是助手", "tools": ["time_query", "weather_nationwide"]}).json()
    conversation = client.post(f"/api/agents/{created['id']}/conversations", headers=headers, json={"title": "新对话"}).json()

    weather = client.post(f"/api/agents/{created['id']}/conversations/{conversation['id']}/messages/stream", headers=headers, json={"content": "广东天气怎么样？"})
    assert weather.status_code == 200
    assert "广州实时天气" in weather.text
    assert "20.0°C" in weather.text

    time = client.post(f"/api/agents/{created['id']}/conversations/{conversation['id']}/messages/stream", headers=headers, json={"content": "现在北京时间几点了？"})
    assert time.status_code == 200
    assert "北京时间：" in time.text


def test_agent_conversation_uses_default_model(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.api.agents.stream_chat", lambda config, messages: iter([("模型已接入", 3)]))
    auth = client.post("/api/auth/register", json={"email": "model-agent@example.com", "password": "password123", "display_name": "Model Agent"}).json()
    headers = {"Authorization": f"Bearer {auth['access_token']}"}
    model = client.post("/api/models", headers=headers, json={"name": "AI 助手模型", "model_name": "test-model", "base_url": "https://example.com/v1", "api_key": "sk-test", "is_default": True})
    assert model.status_code == 201
    agent = client.post(f"/api/agents", headers=headers, json={"name": "模型智能体", "description": "", "system_prompt": "你是助手", "tools": []}).json()
    conversation = client.post(f"/api/agents/{agent['id']}/conversations", headers=headers, json={"title": "新对话"}).json()
    response = client.post(f"/api/agents/{agent['id']}/conversations/{conversation['id']}/messages/stream", headers=headers, json={"content": "请介绍一下你自己"})

    assert response.status_code == 200
    assert "模型已接入" in response.text

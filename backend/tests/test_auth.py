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


def test_register_creates_user_and_personal_workspace(client: TestClient) -> None:
    response = client.post("/api/auth/register", json={"email": "alice@example.com", "password": "password123", "display_name": "Alice"})
    assert response.status_code == 201
    payload = response.json()
    assert payload["user"]["email"] == "alice@example.com"
    assert payload["workspace"]["name"] == "Alice 的工作空间"
    assert payload["workspace"]["role"] == "owner"
    assert payload["access_token"]
    assert payload["refresh_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {payload['access_token']}"})
    assert me.status_code == 200
    assert me.json()["id"] == payload["user"]["id"]

    workspace = client.get("/api/auth/workspace", headers={"Authorization": f"Bearer {payload['access_token']}"})
    assert workspace.status_code == 200
    assert workspace.json()["id"] == payload["workspace"]["id"]


def test_login_refresh_and_duplicate_registration(client: TestClient) -> None:
    registration = {"email": "bob@example.com", "password": "password123", "display_name": "Bob"}
    created = client.post("/api/auth/register", json=registration)
    assert created.status_code == 201

    duplicate = client.post("/api/auth/register", json=registration)
    assert duplicate.status_code == 409

    invalid_login = client.post("/api/auth/login", json={"email": registration["email"], "password": "wrongpass"})
    assert invalid_login.status_code == 401

    login = client.post("/api/auth/login", json={"email": registration["email"], "password": registration["password"]})
    assert login.status_code == 200
    refresh = client.post("/api/auth/refresh", json={"refresh_token": login.json()["refresh_token"]})
    assert refresh.status_code == 200
    assert refresh.json()["user"]["email"] == registration["email"]


def test_protected_endpoint_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/auth/me")
    assert response.status_code == 401

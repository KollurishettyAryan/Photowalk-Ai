import pytest
from fastapi.testclient import TestClient

from main import app

PREFERENCES = {
    "location": "Bangalore",
    "interests": ["Street"],
    "cameraType": "Smartphone",
    "experience": "Beginner",
}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PHOTOWALK_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("AUTH_SECRET", "test-secret")
    return TestClient(app)


def signup(client, email="asha@example.com"):
    return client.post(
        "/auth/signup",
        json={"name": "Asha", "email": email, "password": "password123"},
    )


def test_signup_then_login_with_same_credentials(client):
    assert signup(client).status_code == 201
    response = client.post(
        "/auth/login", json={"email": "ASHA@example.com", "password": "password123"}
    )
    assert response.status_code == 200
    assert response.json()["onboarding_completed"] is False


def test_duplicate_signup_and_wrong_password_rejected(client):
    signup(client)
    assert signup(client).status_code == 409
    bad = client.post(
        "/auth/login", json={"email": "asha@example.com", "password": "wrong-pass"}
    )
    assert bad.status_code == 401


def test_preferences_require_auth_and_mark_onboarding_complete(client):
    assert client.get("/profile/preferences").status_code == 401
    token = signup(client).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    saved = client.put("/profile/preferences", json=PREFERENCES, headers=headers)
    assert saved.status_code == 200
    login = client.post(
        "/auth/login", json={"email": "asha@example.com", "password": "password123"}
    )
    assert login.json()["onboarding_completed"] is True
    loaded = client.get("/profile/preferences", headers=headers).json()
    assert loaded["preferences"]["location"] == "Bangalore"

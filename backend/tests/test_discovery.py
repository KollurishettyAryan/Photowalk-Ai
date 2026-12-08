import pytest
from fastapi.testclient import TestClient

from agents.discovery import parse_intent
from main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PHOTOWALK_DB_PATH", str(tmp_path / "discovery.db"))
    monkeypatch.setenv("AUTH_SECRET", "test-secret")
    return TestClient(app)


def signed_in(client, prefs):
    token = client.post(
        "/auth/signup", json={"name": "Asha Rao", "email": "asha@example.com", "password": "password123"}
    ).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    base = {"interests": ["Street"], "cameraType": "Smartphone", "experience": "Beginner", "location": "Hyderabad"}
    assert client.put("/profile/preferences", json={**base, **prefs}, headers=headers).status_code == 200
    return headers


def discover(client, headers, query=""):
    response = client.post("/agents/discover", json={"query": query}, headers=headers)
    assert response.status_code == 200
    return response.json()


def test_requires_login(client):
    assert client.post("/agents/discover", json={}).status_code == 401


def test_profile_city_is_respected(client):
    headers = signed_in(client, {"location": "Hyderabad"})
    result = discover(client, headers)
    assert result["recommendations"]
    assert {r["event"]["city"] for r in result["recommendations"]} == {"Hyderabad"}


def test_profile_ranking_prefers_interest_and_level(client):
    headers = signed_in(client, {"location": "Bangalore", "interests": ["Street"], "experience": "Beginner"})
    top = discover(client, headers)["recommendations"][0]
    assert top["event"]["style"] == "Street" and top["event"]["level"] == "Beginner"
    assert top["reasons"]


def test_query_overrides_profile_and_filters(client):
    headers = signed_in(client, {"location": "Hyderabad"})
    result = discover(client, headers, "beginner night photography in Mumbai")
    events = [r["event"] for r in result["recommendations"]]
    assert all(e["city"] == "Mumbai" and e["style"] == "Night" and e["level"] == "Beginner" for e in events)


def test_free_filter(client):
    headers = signed_in(client, {"location": "Pune"})
    events = [r["event"] for r in discover(client, headers, "free walks")["recommendations"]]
    assert events and all(e["fee"] == 0 for e in events)


def test_no_match_is_honest(client):
    headers = signed_in(client, {"location": "Jaipur"})
    result = discover(client, headers)
    assert result["recommendations"] == []
    assert "Jaipur" in result["message"] and "Bangalore" in result["message"]


def test_parse_intent_weekend():
    from datetime import date

    intent = parse_intent("street walk this weekend in Bengaluru", today=date(2026, 7, 22))  # Wednesday
    assert intent["city"] == "Bangalore" and intent["style"] == "Street"
    assert (intent["date_from"], intent["date_to"]) == (date(2026, 7, 25), date(2026, 7, 26))


def test_agent_run_is_logged(client):
    headers = signed_in(client, {"location": "Pune"})
    discover(client, headers)
    from database.local_store import connect

    with connect() as conn:
        row = conn.execute("SELECT agent_name, execution_status FROM agent_logs").fetchone()
    assert tuple(row) == ("Discovery Agent", "success")


def match(client, headers, event_id):
    return client.post("/agents/event-match", json={"event_id": event_id}, headers=headers)


def event_id(client, **wanted):
    events = client.get("/events").json()["events"]
    return next(e for e in events if all(e[k] == v for k, v in wanted.items()))["id"]


def test_event_match_scores_fit_and_lists_guidelines(client):
    headers = signed_in(client, {"location": "Bangalore", "interests": ["Street"], "experience": "Beginner"})
    good = match(client, headers, event_id(client, city="Bangalore", style="Street", level="Beginner")).json()
    poor = match(client, headers, event_id(client, city="Delhi", level="Advanced")).json()
    assert good["score"] > poor["score"]
    assert good["strengths"] and good["guidelines"] and good["summary"]
    assert any("Delhi" in note for note in poor["considerations"])


def test_event_match_temple_walk_has_dress_rule(client):
    headers = signed_in(client, {"location": "Chennai"})
    result = match(client, headers, event_id(client, title="Temple Light Study")).json()
    assert any("modestly" in rule for rule in result["guidelines"])


def test_event_match_requires_login_and_real_event(client):
    assert client.post("/agents/event-match", json={"event_id": 1}).status_code == 401
    headers = signed_in(client, {})
    assert match(client, headers, 99999).status_code == 404

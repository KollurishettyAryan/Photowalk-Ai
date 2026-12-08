import pytest
from fastapi.testclient import TestClient

from agents.orchestrator import classify_intent
from main import app
from tests.test_bookings import event_payload, published_event, user


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PHOTOWALK_DB_PATH", str(tmp_path / "orch.db"))
    monkeypatch.setenv("AUTH_SECRET", "test-secret")
    return TestClient(app)


@pytest.mark.parametrize(
    "message,event_id,intent",
    [
        ("Find a beginner-friendly street walk in Bangalore this weekend", None, "discover"),
        ("What settings should I use?", 3, "photography"),
        ("I want to organize a street walk in Pune for 10 people", None, "plan_event"),
        ("Book me into this walk", 3, "register"),
        ("hello", None, "clarify"),
    ],
)
def test_intent_routing(message, event_id, intent):
    assert classify_intent(message, event_id) == intent


def test_orchestrator_requires_login(client):
    assert client.post("/agents/ask", json={"message": "hello there"}).status_code == 401


def test_workflow_a_discovery_then_photography_evaluation(client):
    host, a = user(client, "host"), user(client, "alice")
    published_event(client, host)
    body = client.post("/agents/ask", json={"message": "find nature walks in Pune"}, headers=a).json()
    agents = [s["agent"] for s in body["steps"]]
    assert body["intent"] == "discover"
    assert agents[:2] == ["Orchestrator", "Orchestrator"] and "Discovery Agent" in agents and "Photography Expert" in agents
    assert body["data"]["discovery"]["recommendations"]


def test_workflow_b_plan_event_never_saves(client):
    a = user(client, "alice")
    body = client.post("/agents/ask", json={"message": "I want to organize a street walk in Pune for 10 people next Sunday, free"}, headers=a).json()
    assert body["intent"] == "plan_event" and "Trust & Safety Agent" in [s["agent"] for s in body["steps"]]
    assert "nothing is saved" in body["reply"]
    assert client.get("/events/mine", headers=a).json()["events"] == []


def test_workflow_c_register_only_checks(client):
    host, a = user(client, "host"), user(client, "alice")
    event_id = published_event(client, host)
    body = client.post("/agents/ask", json={"message": "book this walk for me", "event_id": event_id}, headers=a).json()
    assert body["intent"] == "register" and "haven't booked anything" in body["reply"]
    assert client.get("/bookings", headers=a).json()["bookings"] == []


def test_workflow_d_photography_and_unknown_event(client):
    host, a = user(client, "host"), user(client, "alice")
    event_id = published_event(client, host)
    body = client.post("/agents/ask", json={"message": "what should I bring?", "event_id": event_id}, headers=a).json()
    assert body["intent"] == "photography" and body["reply"]
    missing = client.post("/agents/ask", json={"message": "what should I bring?", "event_id": 99999}, headers=a).json()
    assert missing["errors"] and "not found" in missing["reply"].lower()


def ask(client, headers, message, **extra):
    return client.post("/agents/ask", json={"message": message, **extra}, headers=headers).json()


def test_event_questions_are_answered_from_the_event(client):
    host, a = user(client, "host"), user(client, "alice")
    event_id = published_event(client, host)
    body = ask(client, a, "How much does it cost and where do we meet?", event_id=event_id)
    assert body["intent"] == "event_qa" and "100" in body["reply"] and "Pashan Lake" in body["reply"]
    assert body["data"]["focus_event_id"] == event_id


def test_walk_named_in_text_is_recognised(client):
    host, a = user(client, "host"), user(client, "alice")
    published_event(client, host)
    body = ask(client, a, "Tell me about Test sunrise walk")
    assert body["intent"] == "event_qa" and "Test sunrise walk" in body["reply"]


def test_booking_needs_confirmation_then_books(client):
    host, a = user(client, "host"), user(client, "alice")
    event_id = published_event(client, host)
    offer = ask(client, a, "I want to book this walk", event_id=event_id)
    assert offer["data"]["pending_event_id"] == event_id and "haven't booked" in offer["reply"]
    assert client.get("/bookings", headers=a).json()["bookings"] == []
    done = ask(client, a, "Yes, confirm my booking", event_id=event_id, pending_event_id=event_id)
    assert done["data"]["booking"]["status"] == "confirmed" and not done["errors"]
    assert len(client.get("/bookings", headers=a).json()["bookings"]) == 1


def test_declining_books_nothing_and_missing_phone_is_asked_for(client):
    host, a, b = user(client, "host"), user(client, "alice"), user(client, "bob", phone=None)
    event_id = published_event(client, host)
    assert ask(client, a, "no thanks", pending_event_id=event_id)["data"]["pending_event_id"] is None
    asked = ask(client, b, "yes please", pending_event_id=event_id)
    assert "phone" in asked["reply"] and asked["data"]["pending_event_id"] == event_id
    booked = ask(client, b, "98765 43210", pending_event_id=event_id)
    assert booked["data"]["booking"]["status"] == "confirmed"

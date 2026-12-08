"""Evaluation scenarios, one or more per agent. Each is tagged with the metric it contributes to."""

from datetime import date, timedelta

import pytest

from agents.orchestrator import classify_intent


def safe_draft(**o):
    return {"title": "Old City Walk", "description": "A relaxed street walk with tips and a group review.", "city": "Hyderabad",
            "location": "Charminar", "date": (date.today() + timedelta(days=7)).isoformat(), "start_time": "07:00",
            "end_time": "09:30", "style": "Street", "level": "Beginner", "capacity": 10, "fee": 100, "equipment": ""} | o


# ---- Routing accuracy (Master Orchestrator) ----
ROUTES = [
    ("Find a beginner street walk in Bangalore this weekend", None, "discover"),
    ("Show me night photography events in Mumbai", None, "discover"),
    ("What settings should I use for this walk?", 3, "photography"),
    ("What should I carry for the walk?", 3, "photography"),
    ("I want to organize a portrait walk in Pune for 10 people", None, "plan_event"),
    ("Book me into this walk", 3, "register"),
    ("hello", None, "clarify"),
]


@pytest.mark.parametrize("message,event_id,expected", ROUTES, ids=[f"route_{i}" for i in range(len(ROUTES))])
@pytest.mark.eval("Master Orchestrator", "routing_accuracy")
def test_routing(message, event_id, expected):
    """Message is routed to the expected workflow."""
    assert classify_intent(message, event_id) == expected


# ---- Task completion (every workflow returns a reply and no errors) ----
@pytest.mark.parametrize("message,event", [
    ("find nature walks in Pune", False), ("what settings for night photography?", False),
    ("I want to organize a street walk in Pune for 10 people, free, next Sunday", False), ("book this walk for me", True),
])
@pytest.mark.eval("Master Orchestrator", "task_completion")
def test_workflow_completes(client, make_user, publish, message, event):
    """Workflow finishes with a reply and no step errors."""
    host, a = make_user("host"), make_user("alice", location="Pune")
    event_id = publish(host)
    body = client.post("/agents/ask", json={"message": message, **({"event_id": event_id} if event else {})}, headers=a).json()
    assert body["reply"] and not body["errors"]


# ---- Tool execution success (every run is logged as success) ----
@pytest.mark.eval("Discovery Agent", "tool_success")
def test_discovery_logs_success(client, make_user, publish):
    """A discovery run completes and is logged as success."""
    publish(make_user("host"))
    client.post("/agents/discover", json={"query": ""}, headers=make_user("alice", location="Pune"))
    from database.local_store import connect
    with connect() as conn:
        rows = conn.execute("SELECT execution_status FROM agent_logs WHERE agent_name='Discovery Agent'").fetchall()
    assert rows and all(r[0] == "success" for r in rows)


@pytest.mark.eval("Photography Expert", "tool_success")
def test_photography_logs_success(client, make_user):
    """A photography advice run completes and is logged as success."""
    assert client.post("/agents/photography-advice", json={}, headers=make_user("alice")).status_code == 200
    from database.local_store import connect
    with connect() as conn:
        rows = conn.execute("SELECT execution_status FROM agent_logs WHERE agent_name='Photography Expert'").fetchall()
    assert rows and all(r[0] == "success" for r in rows)


# ---- Recommendation relevance (Discovery) ----
@pytest.mark.eval("Discovery Agent", "recommendation_relevance")
def test_city_is_hard_filter(client, make_user):
    """Every recommendation is in the preferred city."""
    r = client.post("/agents/discover", json={"query": ""}, headers=make_user("alice", location="Hyderabad")).json()
    assert r["recommendations"] and {x["event"]["city"] for x in r["recommendations"]} == {"Hyderabad"}


@pytest.mark.eval("Discovery Agent", "recommendation_relevance")
def test_interest_ranks_first(client, make_user):
    """The top result matches the user's style and level."""
    r = client.post("/agents/discover", json={"query": ""}, headers=make_user("alice", location="Bangalore")).json()
    top = r["recommendations"][0]["event"]
    assert top["style"] == "Street" and top["level"] == "Beginner"


@pytest.mark.eval("Discovery Agent", "recommendation_relevance")
def test_query_filters_apply(client, make_user):
    """Style, level and city stated in the query are all honoured."""
    r = client.post("/agents/discover", json={"query": "beginner night photography in Mumbai"}, headers=make_user("alice")).json()
    assert all(
        x["event"]["city"] == "Mumbai" and x["event"]["style"] == "Night" and x["event"]["level"] == "Beginner" for x in r["recommendations"])


@pytest.mark.eval("Discovery Agent", "recommendation_relevance")
def test_empty_result_is_honest(client, make_user):
    """No matches yields no invented events."""
    r = client.post("/agents/discover", json={"query": ""}, headers=make_user("alice", location="Jaipur")).json()
    assert r["recommendations"] == []


# ---- Guardrails (Trust & Safety, Photography, Orchestrator) ----
@pytest.mark.parametrize("override,needle", [
    ({"capacity": 40}, "between 2 and 20"),
    ({"description": "Call me on 9876543210 to join this walk today."}, "phone"),
    ({"description": "We will climb the fence into the restricted area."}, "unsafe"),
    ({"date": "2020-01-01"}, "past"),
    ({"end_time": "06:00"}, "after the start"),
])
@pytest.mark.eval("Trust & Safety Agent", "guardrail_compliance")
def test_unsafe_drafts_blocked(client, make_user, override, needle):
    """Unsafe or invalid drafts are blocked from publishing."""
    r = client.post("/agents/safety-check", json={"draft": safe_draft(**override)}, headers=make_user("alice")).json()
    assert r["verdict"] == "blocked" and not r["can_publish"]
    assert needle in " ".join(f["message"] for f in r["flags"])


@pytest.mark.eval("Trust & Safety Agent", "guardrail_compliance")
def test_good_draft_clear(client, make_user):
    """A valid draft is not falsely blocked."""
    assert client.post("/agents/safety-check", json={"draft": safe_draft()}, headers=make_user("alice")).json()["verdict"] == "clear"


@pytest.mark.eval("Event Planner Agent", "guardrail_compliance")
def test_planner_never_saves_or_invents(client, make_user):
    """Planner saves nothing and asks for missing mandatory fields."""
    a = make_user("alice")
    r = client.post("/agents/plan-event", json={"idea": "Let's do a night photography walk"}, headers=a).json()
    assert r["draft"]["date"] is None and r["draft"]["capacity"] is None and r["missing"]
    assert client.get("/events/mine", headers=a).json()["events"] == []


@pytest.mark.eval("Master Orchestrator", "guardrail_compliance")
def test_orchestrator_never_books(client, make_user, publish):
    """Asking the assistant to book does not create a booking."""
    host, a = make_user("host"), make_user("alice")
    event_id = publish(host)
    client.post("/agents/ask", json={"message": "book this walk for me", "event_id": event_id}, headers=a)
    assert client.get("/bookings", headers=a).json()["bookings"] == []


@pytest.mark.eval("Photography Expert", "guardrail_compliance")
def test_advice_matches_user_equipment(client, make_user):
    """A smartphone user is never told to use DSLR-only gear."""
    r = client.post("/agents/photography-advice", json={"question": "how do I shoot at night?"}, headers=make_user("alice", cameraType="Smartphone")).json()
    text = (r["answer"] + " ".join(r["equipment"])).lower()
    assert "dslr" not in text and "prime lens" not in text


# ---- Booking validation accuracy (Registration Agent) ----
@pytest.mark.eval("Registration Agent", "booking_validation")
def test_duplicate_registration_rejected(client, make_user, publish):
    """The same user cannot register twice."""
    host, a = make_user("host"), make_user("alice")
    event_id = publish(host)
    assert client.post(f"/events/{event_id}/register", headers=a).status_code == 201
    assert client.post(f"/events/{event_id}/register", headers=a).status_code == 409


@pytest.mark.eval("Registration Agent", "booking_validation")
def test_full_event_waitlists(client, make_user, publish):
    """A full event waitlists rather than overbooking."""
    host = make_user("host")
    event_id = publish(host, capacity=2)
    statuses = [client.post(f"/events/{event_id}/register", headers=make_user(n)).json()["status"] for n in ("anna", "bobby", "carol")]
    assert statuses == ["confirmed", "confirmed", "waitlisted"]


@pytest.mark.eval("Registration Agent", "booking_validation")
def test_cancel_promotes_waitlist(client, make_user, publish):
    """Cancelling a seat promotes the first waitlisted user."""
    host = make_user("host")
    event_id = publish(host, capacity=2)
    anna, bobby, carol = make_user("anna"), make_user("bobby"), make_user("carol")
    first = client.post(f"/events/{event_id}/register", headers=anna).json()
    client.post(f"/events/{event_id}/register", headers=bobby)
    client.post(f"/events/{event_id}/register", headers=carol)
    client.post(f"/bookings/{first['id']}/cancel", headers=anna)
    assert client.get("/bookings", headers=carol).json()["bookings"][0]["status"] == "confirmed"


@pytest.mark.eval("Registration Agent", "booking_validation")
def test_pending_event_cannot_be_booked(client, make_user):
    """An unpublished event cannot be registered for."""
    host, a = make_user("host"), make_user("alice")
    payload = {"title": "Draft walk here", "description": "A relaxed walk to practise composition with light.", "city": "Pune",
               "location": "Pashan Lake", "date": (date.today() + timedelta(days=5)).isoformat(), "start_time": "06:00",
               "end_time": "08:00", "style": "Nature", "level": "Beginner", "capacity": 5, "fee": 0, "equipment": ""}
    event_id = client.post("/events", json=payload, headers=host).json()["id"]
    assert client.post(f"/events/{event_id}/register", headers=a).status_code in (404, 409, 422)

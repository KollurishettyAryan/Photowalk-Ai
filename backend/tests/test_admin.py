from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PHOTOWALK_DB_PATH", str(tmp_path / "admin.db"))
    monkeypatch.setenv("AUTH_SECRET", "test-secret")
    return TestClient(app)


def login(client, email, password):
    return {"Authorization": f"Bearer {client.post('/auth/login', json={'email': email, 'password': password}).json()['token']}"}


def test_admin_requires_login(client):
    assert client.get("/admin/logs").status_code == 401
    assert client.get("/admin/evaluations").status_code == 401


def test_logs_summarise_real_runs(client):
    token = client.post("/auth/signup", json={"name": "Asha Rao", "email": "asha@example.com", "password": "password123"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    admin = login(client, "admin@gmail.com", "admin1234")
    assert client.get("/admin/logs", headers=headers).status_code == 403  # members can't see the admin pages
    assert client.get("/admin/logs", headers=admin).json() == {"agents": [], "runs": []}
    client.post("/agents/photography-advice", json={}, headers=headers)
    data = client.get("/admin/logs", headers=admin).json()
    assert data["agents"][0]["agent"] == "Photography Expert" and data["agents"][0]["runs"] == 1
    assert client.get("/admin/logs", params={"agent": "Discovery Agent"}, headers=admin).json()["runs"] == []


def test_only_the_admin_approves_or_denies_walks(client):
    token = client.post("/auth/signup", json={"name": "Host Person", "email": "host@example.com", "password": "password123"}).json()["token"]
    host = {"Authorization": f"Bearer {token}"}
    admin = login(client, "admin@gmail.com", "admin1234")
    assert client.get("/auth/me", headers=admin).json()["user"]["role"] == "admin"
    payload = {
        "title": "Test sunrise walk", "description": "A relaxed sunrise walk to practise composition with natural light.",
        "city": "Pune", "location": "Pashan Lake", "date": (date.today() + timedelta(days=5)).isoformat(),
        "start_time": "06:00", "end_time": "08:00", "style": "Nature", "level": "Beginner", "capacity": 4, "fee": 0,
    }
    first, second = (client.post("/events", json=payload, headers=host).json()["id"] for _ in range(2))

    assert client.post(f"/events/{first}/publish", headers=host).status_code in (404, 405)  # hosts can't self-publish
    assert client.post(f"/admin/events/{first}/approve", headers=host).status_code == 403
    pending = client.get("/admin/events", params={"status": "pending_approval"}, headers=admin).json()["events"]
    assert {e["id"] for e in pending} >= {first, second}
    assert pending[0]["host"]["email"] == "host@example.com" and "walks_hosted" in pending[0]["host"]["stats"]

    assert client.post(f"/admin/events/{first}/approve", headers=admin).json()["status"] == "published"
    assert client.get(f"/events/{first}").status_code == 200
    withdrawn = client.post(f"/admin/events/{first}/deny", json={"reason": "Please update the event details."}, headers=admin)
    assert withdrawn.status_code == 200 and withdrawn.json()["status"] == "rejected"
    assert withdrawn.json()["review_note"] == "Please update the event details."

    denied = client.post(f"/admin/events/{second}/deny", json={"reason": "Please add the exact meeting point."}, headers=admin).json()
    assert denied["status"] == "rejected" and denied["review_note"] == "Please add the exact meeting point."
    assert client.get(f"/events/{second}").status_code == 404
    resubmitted = client.put(f"/events/{second}", json={**payload, "location": "Pashan Lake north gate"}, headers=host).json()
    assert resubmitted["status"] == "pending_approval" and resubmitted["review_note"] is None


def test_admin_denial_of_published_walk_cancels_confirmed_and_waitlisted_bookings(client):
    host_token = client.post(
        "/auth/signup", json={"name": "Host Person", "email": "host@example.com", "password": "password123"}
    ).json()["token"]
    guest_tokens = [
        client.post(
            "/auth/signup", json={"name": f"Guest {n}", "email": f"guest{n}@example.com", "password": "password123"}
        ).json()["token"]
        for n in (1, 2, 3)
    ]
    host = {"Authorization": f"Bearer {host_token}"}
    guests = [{"Authorization": f"Bearer {token}"} for token in guest_tokens]
    admin_headers = login(client, "admin@gmail.com", "admin1234")
    for headers in guests:
        client.put("/profile/phone", json={"phone": "9876543210"}, headers=headers)

    payload = {
        "title": "Live walk to withdraw", "description": "A relaxed sunrise walk to practise composition with natural light.",
        "city": "Pune", "location": "Pashan Lake", "date": (date.today() + timedelta(days=5)).isoformat(),
        "start_time": "06:00", "end_time": "08:00", "style": "Nature", "level": "Beginner", "capacity": 2, "fee": 0,
    }
    event_id = client.post("/events", json=payload, headers=host).json()["id"]
    client.post(f"/admin/events/{event_id}/approve", headers=admin_headers)
    confirmed = client.post(f"/events/{event_id}/register", headers=guests[0]).json()
    second_confirmed = client.post(f"/events/{event_id}/register", headers=guests[1]).json()
    waitlisted = client.post(f"/events/{event_id}/register", headers=guests[2]).json()
    assert confirmed["status"] == "confirmed" and waitlisted["status"] == "waitlisted"
    assert second_confirmed["status"] == "confirmed"

    assert client.post(
        f"/admin/events/{event_id}/deny", json={"reason": "Bad"}, headers=admin_headers
    ).status_code == 422
    assert client.post(
        f"/admin/events/{event_id}/deny", json={"reason": "     "}, headers=admin_headers
    ).status_code == 422
    assert client.post(
        f"/admin/events/{event_id}/deny", json={"reason": "Unsafe route details"}, headers=host
    ).status_code == 403
    denied = client.post(
        f"/admin/events/{event_id}/deny",
        json={"reason": "Please revise the route for safety."},
        headers=admin_headers,
    )
    assert denied.status_code == 200
    assert denied.json()["status"] == "rejected"
    assert denied.json()["review_note"] == "Please revise the route for safety."
    assert client.get(f"/events/{event_id}").status_code == 404
    assert client.get(f"/events/{event_id}", headers=host).json()["review_note"] == "Please revise the route for safety."
    assert [b["status"] for b in client.get("/bookings", headers=guests[0]).json()["bookings"]] == ["cancelled"]
    assert [b["status"] for b in client.get("/bookings", headers=guests[1]).json()["bookings"]] == ["cancelled"]
    assert [b["status"] for b in client.get("/bookings", headers=guests[2]).json()["bookings"]] == ["cancelled"]
    assert client.post(f"/events/{event_id}/register", headers=guests[0]).status_code == 404

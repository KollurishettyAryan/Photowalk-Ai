from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PHOTOWALK_DB_PATH", str(tmp_path / "bookings.db"))
    monkeypatch.setenv("AUTH_SECRET", "test-secret")
    return TestClient(app)


def user(client, name, phone="9876543210"):
    token = client.post(
        "/auth/signup", json={"name": name, "email": f"{name}@example.com", "password": "password123"}
    ).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    if phone:
        client.put("/profile/phone", json={"phone": phone}, headers=headers)
    return headers


def event_payload(**overrides):
    payload = {
        "title": "Test sunrise walk",
        "description": "A relaxed sunrise walk to practise composition with natural light.",
        "city": "Pune",
        "location": "Pashan Lake",
        "date": (date.today() + timedelta(days=5)).isoformat(),
        "start_time": "06:00",
        "end_time": "08:00",
        "style": "Nature",
        "level": "Beginner",
        "capacity": 2,
        "fee": 100,
        "equipment": "Any camera",
    }
    return {**payload, **overrides}


def admin(client):
    token = client.post("/auth/login", json={"email": "admin@gmail.com", "password": "admin1234"}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def published_event(client, host):
    created = client.post("/events", json=event_payload(), headers=host).json()
    client.post(f"/admin/events/{created['id']}/approve", headers=admin(client))
    return created["id"]


def test_sample_walks_belong_to_the_default_host(client, monkeypatch):
    monkeypatch.setenv("PHOTOWALK_DEFAULT_HOST_EMAIL", "Aryan@Example.com")
    other = user(client, "other")
    assert client.get("/events/mine", headers=other).json()["events"] == []
    aryan = user(client, "aryan")
    upcoming = client.get("/events", params={"limit": 100}).json()["events"]
    assert upcoming and all(e["date"] >= date.today().isoformat() for e in upcoming)  # past walks are not listed
    mine = client.get("/events/mine", headers=aryan).json()["events"]
    assert {e["organizer"] for e in mine} == {"aryan"} and len(mine) == len(upcoming) + 5
    own = published_event(client, other)
    assert client.get(f"/events/{own}").json()["organizer"] == "other"

    aryan_id = mine[0]["organizer_id"]
    profile = client.get(f"/hosts/{aryan_id}").json()
    # Sample history: 5 completed walks at 9/10, 7/8, 10/12, 6/10 and 6/6 places, and 3 walks joined as a guest.
    assert profile["stats"] == {"walks_hosted": 5, "upcoming_walks": len(upcoming), "walks_joined": 3,
                                "attendance_score": 4.2, "total_attendees": 38}
    assert len(profile["past"]) == 5 and "email" not in profile
    past_id = profile["past"][0]["id"]
    assert client.get(f"/events/{past_id}/registration-check", headers=other).json()["can_register"] is False
    assert client.post(f"/events/{upcoming[0]['id']}/register", headers=other).status_code == 201
    assert client.get("/hosts/99999").status_code == 404


def test_profile_photo_must_be_an_upload(client):
    alice = user(client, "alice")
    assert client.put("/profile/avatar", json={"avatar_url": "https://evil.example/x.jpg"}, headers=alice).status_code == 422
    url = client.post("/uploads", content=b"\x89PNG\r\n\x1a\n" + b"0" * 64, headers=alice).json()["url"]
    assert client.put("/profile/avatar", json={"avatar_url": url}, headers=alice).json()["avatar"] == url
    host_id = client.get("/auth/me", headers=alice).json()["user"]["id"]
    assert client.get(f"/hosts/{host_id}").json()["avatar"] == url
    event_id = published_event(client, alice)
    assert client.get(f"/events/{event_id}").json()["organizer_avatar"] == url
    assert client.put("/profile/avatar", json={"avatar_url": ""}, headers=alice).json()["avatar"] is None


def test_host_edits_an_upcoming_walk(client):
    host, a, b, c, d = (user(client, n) for n in ("host", "anna", "bala", "chitra", "dev"))
    event_id = client.post("/events", json=event_payload(capacity=3), headers=host).json()["id"]
    client.post(f"/admin/events/{event_id}/approve", headers=admin(client))
    image = client.get(f"/events/{event_id}").json()["image"]
    for guest in (a, b, c, d):
        client.post(f"/events/{event_id}/register", headers=guest)  # three confirmed, d waitlisted

    assert client.put(f"/events/{event_id}", json=event_payload(title="Edited walk"), headers=a).status_code == 404
    too_small = client.put(f"/events/{event_id}", json=event_payload(capacity=2), headers=host)
    assert too_small.status_code == 409 and "3 people" in too_small.json()["detail"]

    edited = client.put(f"/events/{event_id}", json=event_payload(title="Edited sunrise walk", capacity=5, fee=150), headers=host)
    assert edited.status_code == 200
    walk = client.get(f"/events/{event_id}").json()
    assert walk["title"] == "Edited sunrise walk" and walk["fee"] == 150 and walk["image"] == image
    assert walk["spots_left"] == 1  # the waitlisted guest got one of the new places
    assert client.get("/bookings", headers=d).json()["bookings"][0]["status"] == "confirmed"
    assert client.get("/bookings", headers=a).json()["bookings"][0]["amount"] == 100  # existing bookings keep their price


def test_new_events_need_organizer_approval_and_are_not_public(client):
    host = user(client, "host")
    created = client.post("/events", json=event_payload(), headers=host)
    assert created.status_code == 201 and created.json()["status"] == "pending_approval"
    assert client.get(f"/events/{created.json()['id']}").status_code == 404
    other = user(client, "other")
    assert client.get(f"/events/{created.json()['id']}/attendees", headers=other).status_code == 404
    assert client.post(f"/admin/events/{created.json()['id']}/approve", headers=admin(client)).json()["status"] == "published"


def test_whos_going_shows_more_to_the_host(client):
    host, anna, bala = user(client, "host"), user(client, "anna"), user(client, "bala")
    client.put("/profile/preferences", json={"location": "Pune", "interests": ["Street"], "cameraType": "Mirrorless", "cameraModel": "Sony A7 III", "experience": "Beginner"}, headers=anna)
    event_id = client.post("/events", json=event_payload(capacity=2), headers=host).json()["id"]
    assert client.get(f"/events/{event_id}", headers=host).json()["status"] == "pending_approval"  # the host can open it while in review
    assert client.get(f"/events/{event_id}", headers=anna).status_code == 404
    client.post(f"/admin/events/{event_id}/approve", headers=admin(client))
    client.post(f"/events/{event_id}/register", headers=anna)
    client.post(f"/events/{event_id}/register", headers=bala)
    client.post(f"/events/{event_id}/register", headers=user(client, "chitra"))  # waitlisted

    public = client.get(f"/events/{event_id}/attendees").json()
    assert [p["name"] for p in public["going"]] == ["anna", "bala"] and public["waitlist_count"] == 1
    assert public["full_view"] is False and public["waitlist"] == [] and set(public["going"][0]) == {"id", "name", "avatar"}
    as_host = client.get(f"/events/{event_id}/attendees", headers=host).json()
    assert as_host["full_view"] and [p["name"] for p in as_host["waitlist"]] == ["chitra"]
    assert as_host["going"][0] | {"registered_at": None} == {
        "id": as_host["going"][0]["id"], "name": "anna", "avatar": None, "registered_at": None,
        "email": "anna@example.com", "phone": "9876543210", "device": "Mirrorless (Sony A7 III)",
    }


def test_booking_needs_a_phone_number_which_is_saved(client):
    host, guest = user(client, "host"), user(client, "guest", phone=None)
    event_id = published_event(client, host)
    assert client.post(f"/events/{event_id}/register", headers=guest).status_code == 422
    assert client.post(f"/events/{event_id}/register", json={"phone": "12ab"}, headers=guest).status_code == 422
    assert client.post(f"/events/{event_id}/register", json={"phone": "+91 98765 43210"}, headers=guest).status_code == 201
    assert client.get("/auth/me", headers=guest).json()["user"]["phone"] == "+919876543210"


def test_event_validation(client):
    host = user(client, "host")
    past = event_payload(date=(date.today() - timedelta(days=1)).isoformat())
    assert client.post("/events", json=past, headers=host).status_code == 422
    assert client.post("/events", json=event_payload(capacity=500), headers=host).status_code == 422
    assert client.post("/events", json=event_payload(end_time="05:00"), headers=host).status_code == 422
    assert client.post("/events", json=event_payload()).status_code == 401


def test_register_blocks_duplicates_and_waitlists_when_full(client):
    host, a, b, c = (user(client, n) for n in ("host", "alice", "bobby", "carol"))
    event_id = published_event(client, host)
    first = client.post(f"/events/{event_id}/register", headers=a).json()
    assert first["status"] == "confirmed" and first["payment_status"] == "demo_pending"
    assert client.post(f"/events/{event_id}/register", headers=a).status_code == 409
    assert client.post(f"/events/{event_id}/register", headers=b).json()["status"] == "confirmed"
    waitlisted = client.post(f"/events/{event_id}/register", headers=c).json()
    assert waitlisted["status"] == "waitlisted"
    assert client.get(f"/events/{event_id}").json()["spots_left"] == 0

    # Cancelling a confirmed seat promotes the waitlisted user; others can't cancel it.
    assert client.post(f"/bookings/{first['id']}/cancel", headers=b).status_code == 404
    assert client.post(f"/bookings/{first['id']}/cancel", headers=a).json()["status"] == "cancelled"
    assert client.get("/bookings", headers=c).json()["bookings"][0]["status"] == "confirmed"
    assert client.post(f"/bookings/{first['id']}/cancel", headers=a).status_code == 409


def test_registration_check_is_read_only_and_message_matches_db(client):
    host, a, b = (user(client, n) for n in ("host", "alice", "bobby"))
    event_id = published_event(client, host)
    check = client.get(f"/events/{event_id}/registration-check", headers=a).json()
    assert check["can_register"] and check["would_be"] == "confirmed" and check["spots_left"] == 2
    assert client.get("/bookings", headers=a).json()["bookings"] == []  # check wrote nothing

    booked = client.post(f"/events/{event_id}/register", headers=a).json()
    assert "confirmed" in booked["message"] and "no real payment" in booked["message"]
    again = client.get(f"/events/{event_id}/registration-check", headers=a).json()
    assert not again["can_register"] and "already" in again["reason"]
    assert client.get(f"/events/{event_id}/registration-check", headers=b).json()["spots_left"] == 1
    assert client.get(f"/events/{event_id}/registration-check").status_code == 401


def test_register_requires_auth_and_published_event(client):
    host = user(client, "host")
    draft = client.post("/events", json=event_payload(), headers=host).json()["id"]
    assert client.post(f"/events/{draft}/register").status_code == 401
    assert client.post(f"/events/{draft}/register", headers=host).status_code == 404


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture()
def pictures(tmp_path, monkeypatch):
    """A small Pictures folder: two described photos (one already on the homepage) and two new, undescribed files."""
    from PIL import Image

    folder = tmp_path / "Pictures" / "Hyderabad"
    folder.mkdir(parents=True)
    for name in ("Hyderabad (7).jpg", "Hyderabad(11).jpg", "Golconda fort at dawn.jpg", "Hyderabad (99).jpg"):
        Image.new("RGB", (2400, 1200), "orange").save(folder / name)
    monkeypatch.setenv("PHOTOWALK_PICTURES_DIR", str(tmp_path / "Pictures"))
    return folder


def test_new_event_gets_an_unused_cover_photo_from_the_pictures_folder(client, pictures):
    from agents.tools.photo_tools import picture_url

    host = user(client, "host")
    walk = event_payload(title="Cable bridge lights", city="Hyderabad", location="Durgam Cheruvu", style="Night",
                         description="Night photography of the lit cable bridge over the lake, with long exposures.")
    first = client.post("/events", json=walk, headers=host).json()
    assert first["image"] == picture_url("Hyderabad/Hyderabad (7).jpg")
    served = client.get(first["image"].removeprefix("/api"))
    assert served.headers["content-type"] == "image/jpeg" and served.content[:3] == b"\xff\xd8\xff"
    # The bridge is now taken, so the same walk gets a different photo.
    assert client.post("/events", json=walk, headers=host).json()["image"] != first["image"]
    assert client.get("/pictures/Hyderabad/..%2Fsecret.jpg").status_code == 404


def test_photo_suggestions_skip_used_photos_and_read_new_files(client, pictures):
    host = user(client, "host")
    body = {"title": "Golconda and Charminar at sunrise", "city": "Hyderabad", "location": "Golconda",
            "style": "Architecture", "description": "Heritage walk from the fort to Charminar."}
    result = client.post("/agents/suggest-photo", json=body, headers=host).json()
    labels = [s["label"] for s in result["suggestions"]]
    assert labels[0] == "Golconda fort at dawn"  # new file, described from its name
    assert "Charminar from a busy lane" not in labels  # already on a seeded walk
    assert result["chosen_by"] == "rules" and result["note"]  # tests run without the LLM
    assert (result["available"], result["total"]) == (3, 4)


def test_llm_chooses_from_the_shortlist_but_not_a_different_place(client, pictures, monkeypatch):
    import agents.planner as planner

    host = user(client, "host")
    body = {"title": "Old city stroll", "city": "Hyderabad", "location": "Hyderabad", "style": "Street",
            "description": "A relaxed walk to photograph daily life."}
    monkeypatch.setattr(planner, "complete", lambda *a, **k: "Photo 3")
    llm = client.post("/agents/suggest-photo", json=body, headers=host).json()
    assert llm["chosen_by"] == "llm" and llm["suggestions"][0]["label"] == "Photo from Hyderabad"

    # With a named place in the walk, the LLM can't pass over the photo of that place.
    body["location"] = "Durgam Cheruvu"
    guarded = client.post("/agents/suggest-photo", json=body, headers=host).json()
    assert guarded["chosen_by"] == "rules" and guarded["suggestions"][0]["label"] == "Durgam Cheruvu cable bridge"


def test_uploaded_cover_photo_is_validated_and_used(client):
    host = user(client, "host")
    assert client.post("/uploads", content=b"not an image", headers=host).status_code == 415
    assert client.post("/uploads", content=PNG).status_code == 401
    uploaded = client.post("/uploads", content=PNG, headers=host).json()["url"]
    assert client.get(uploaded.removeprefix("/api")).content == PNG
    created = client.post("/events", json=event_payload(image_url=uploaded), headers=host).json()
    assert created["image"] == uploaded
    bogus = client.post("/events", json=event_payload(image_url="https://evil.example/x.jpg"), headers=host)
    assert bogus.status_code == 422

import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PHOTOWALK_DB_PATH", str(tmp_path / "photo.db"))
    monkeypatch.setenv("AUTH_SECRET", "test-secret")
    return TestClient(app)


def signed_in(client, **prefs):
    token = client.post(
        "/auth/signup", json={"name": "Ravi Kumar", "email": "ravi@example.com", "password": "password123"}
    ).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    base = {"interests": ["Street"], "cameraType": "Smartphone", "experience": "Beginner", "location": "Bangalore"}
    client.put("/profile/preferences", json={**base, **prefs}, headers=headers)
    return headers


def advise(client, headers, **body):
    response = client.post("/agents/photography-advice", json=body, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def night_event_id(client):
    events = client.get("/events", params={"style": "Night"}).json()["events"]
    return events[0]["id"], events[0]


def test_requires_login(client):
    assert client.post("/agents/photography-advice", json={}).status_code == 401


def test_smartphone_user_gets_phone_advice_for_night_walk(client):
    headers = signed_in(client, cameraType="Smartphone")
    event_id, _ = night_event_id(client)
    result = advise(client, headers, event_id=event_id)
    text = " ".join(result["equipment"] + result["tips"] + [result["settings"]]).lower()
    assert result["style"] == "Night" and result["time_of_day"] == "night"
    assert "night mode" in text
    assert "dslr" not in text and "prime lens" not in text


def test_dslr_user_gets_camera_advice(client):
    headers = signed_in(client, cameraType="DSLR", cameraModel="Nikon D5600", lensDetails="18-55mm kit")
    event_id, _ = night_event_id(client)
    result = advise(client, headers, event_id=event_id)
    text = " ".join(result["equipment"]).lower()
    assert "tripod" in text and "18-55mm kit" in text
    assert "iso" in result["settings"].lower()


def test_beginner_gets_simple_guidance(client):
    headers = signed_in(client, experience="Beginner")
    result = advise(client, headers)
    assert any("keep it simple" in tip.lower() for tip in result["tips"])
    assert len(result["themes"]) == 2


def test_question_focus_and_source(client):
    headers = signed_in(client, interests=["Portrait"], cameraType="Mirrorless")
    result = advise(client, headers, question="What should I carry for a walk?")
    assert result["answer_source"] == "rules"  # LLM is off in tests
    assert "bring:" in result["answer"] and result["style"] == "Portrait"


def test_question_can_pick_night_style(client):
    headers = signed_in(client, cameraType="Smartphone")
    result = advise(client, headers, question="Any tips for shooting in the dark?")
    assert result["style"] == "Night"


def test_unknown_event_404(client):
    headers = signed_in(client)
    response = client.post("/agents/photography-advice", json={"event_id": 99999}, headers=headers)
    assert response.status_code == 404


def test_llm_answer_rejected_if_it_contradicts_camera(client, monkeypatch):
    from agents import llm

    monkeypatch.setattr(llm, "complete", lambda *a, **k: "Mount your DSLR with a prime lens and shoot wide open.")
    headers = signed_in(client, cameraType="Smartphone")
    result = advise(client, headers, question="settings for street?")
    assert result["answer_source"] == "rules"


def test_good_llm_answer_is_used(client, monkeypatch):
    from agents import llm

    monkeypatch.setattr(llm, "complete", lambda *a, **k: "Use Night mode and brace your phone against a wall.")
    headers = signed_in(client, cameraType="Smartphone")
    result = advise(client, headers, question="how do I shoot at night?")
    assert result["answer_source"] == "ai"

import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PHOTOWALK_DB_PATH", str(tmp_path / "events.db"))
    return TestClient(app)


def test_seed_has_20_plus_labelled_sample_events_in_required_cities(client):
    events = client.get("/events?limit=100").json()["events"]
    assert len(events) >= 20
    assert all(e["is_sample"] for e in events)
    cities = {e["city"] for e in events}
    assert {"Bangalore", "Hyderabad", "Chennai", "Mumbai", "Delhi"} <= cities
    assert len({e["style"] for e in events}) >= 5
    assert len({e["fee"] for e in events}) >= 3


def test_filters_and_sort(client):
    free_blr = client.get("/events?city=Bangalore&price=free").json()["events"]
    assert free_blr and all(e["city"] == "Bangalore" and e["fee"] == 0 for e in free_blr)
    cheap_first = [e["fee"] for e in client.get("/events?sort=price-asc").json()["events"]]
    assert cheap_first == sorted(cheap_first)
    assert client.get("/events?q=zzzz").json()["events"] == []
    assert client.get("/events?price=bogus").status_code == 422


def test_event_detail_and_not_found(client):
    first = client.get("/events").json()["events"][0]
    detail = client.get(f"/events/{first['id']}").json()
    assert detail["title"] == first["title"] and detail["spots_left"] == detail["capacity"]
    assert client.get("/events/99999").status_code == 404

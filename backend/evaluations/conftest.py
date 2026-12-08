"""Evaluation harness.

Every scenario is a pytest test tagged with @pytest.mark.eval(agent, metric). When the suite runs,
each real pass/fail outcome is recorded to results/latest.json, and the admin dashboard computes
its numbers only from that file. Nothing here is estimated or hard-coded."""

import json
import platform
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from main import app

RESULTS = Path(__file__).parent / "results" / "latest.json"
_records: list[dict] = []


def pytest_configure(config):
    config.addinivalue_line("markers", "eval(agent, metric): evaluation scenario for an agent and a tracked metric")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    marker = item.get_closest_marker("eval")
    if marker is None or not (report.when == "call" or (report.when == "setup" and report.failed)):
        return
    agent, metric = marker.args
    _records.append({
        "id": item.name,
        "agent": agent,
        "metric": metric,
        "description": (item.function.__doc__ or item.name).strip(),
        "passed": report.passed,
        "detail": "" if report.passed else str(report.longreprtext).strip().splitlines()[-1][:300],
    })


def pytest_sessionfinish(session, exitstatus):
    if not _records:
        return
    metrics: dict[str, dict] = {}
    for r in _records:
        bucket = metrics.setdefault(r["metric"], {"passed": 0, "total": 0})
        bucket["total"] += 1
        bucket["passed"] += int(r["passed"])
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "llm": "off (deterministic paths evaluated)",
        "total": len(_records),
        "passed": sum(r["passed"] for r in _records),
        "metrics": metrics,
        "scenarios": _records,
    }
    RESULTS.parent.mkdir(exist_ok=True)
    RESULTS.write_text(json.dumps(payload, indent=2), encoding="utf-8")


@pytest.fixture(autouse=True)
def no_live_llm(monkeypatch):
    monkeypatch.setenv("PHOTOWALK_LLM", "off")


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PHOTOWALK_DB_PATH", str(tmp_path / "eval.db"))
    monkeypatch.setenv("AUTH_SECRET", "eval-secret")
    return TestClient(app)


@pytest.fixture()
def make_user(client):
    def _make(name: str = "alice", **prefs) -> dict:
        token = client.post("/auth/signup", json={"name": name.title() + " Test", "email": f"{name}@example.com", "password": "password123"}).json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        base = {"interests": ["Street"], "cameraType": "Smartphone", "experience": "Beginner", "location": "Bangalore"}
        client.put("/profile/preferences", json={**base, **prefs}, headers=headers)
        client.put("/profile/phone", json={"phone": "9876543210"}, headers=headers)
        return headers

    return _make


@pytest.fixture()
def publish(client):
    def _publish(host: dict, **overrides) -> int:
        payload = {
            "title": "Eval sunrise walk", "description": "A relaxed sunrise walk to practise composition with natural light.",
            "city": "Pune", "location": "Pashan Lake", "date": (date.today() + timedelta(days=5)).isoformat(),
            "start_time": "06:00", "end_time": "08:00", "style": "Nature", "level": "Beginner", "capacity": 2, "fee": 100, "equipment": "",
        } | overrides
        event_id = client.post("/events", json=payload, headers=host).json()["id"]
        token = client.post("/auth/login", json={"email": "admin@gmail.com", "password": "admin1234"}).json()["token"]
        client.post(f"/admin/events/{event_id}/approve", headers={"Authorization": f"Bearer {token}"})
        return event_id

    return _publish

from datetime import date

from agents.planner import plan
from agents.safety import review_draft

TODAY = date(2030, 1, 2)  # a Wednesday


def test_planner_extracts_stated_facts():
    r = plan("I want to organize a street photography walk in Bangalore for 15 people next Sunday, charging ₹199.", TODAY)
    d = r["draft"]
    assert (d["city"], d["style"], d["capacity"], d["fee"]) == ("Bangalore", "Street", 15, 199)
    assert d["date"] == "2030-01-06"
    assert [m["field"] for m in r["missing"]] == ["location"]
    assert d["location"] == "" and d["title"] == "Street photography walk" and "title" in r["stated"]
    assert "description" in r["suggested"]


def test_planner_asks_instead_of_guessing():
    r = plan("Let's do a night photography walk", TODAY)
    assert {m["field"] for m in r["missing"]} == {"city", "location", "date", "capacity", "fee"}
    assert r["draft"]["date"] is None and r["draft"]["capacity"] is None
    assert r["draft"]["start_time"] == "19:30"


def test_planner_reads_dates_times_and_title_as_written():
    r = plan("A street style, morning walk photography in Hyderabad. Date 26th november 2026 morning 6am to 8am, "
             "free entry, 5 people can join.", TODAY)
    d = r["draft"]
    assert (d["title"], d["date"], d["start_time"], d["end_time"], d["location"]) == (
        "Morning walk photography", "2026-11-26", "06:00", "08:00", "")
    assert {"title", "end_time"} <= set(r["stated"]) and "location" in {m["field"] for m in r["missing"]}
    cases = {
        "walk on 05-02-2030 from 7:30 pm till 10": ("2030-02-05", "19:30", "22:00"),
        "walk on 2030/03/01 at 6:30am for 2 hours": ("2030-03-01", "06:30", "08:30"),
        "walk on the twenty-eighth of February, 6 to 8 in the evening": ("2030-02-28", "18:00", "20:00"),
        "walk on 12/27/2030, 4pm-6pm": ("2030-12-27", "16:00", "18:00"),
        "walk on Jan 3rd until 8:30am": ("2030-01-03", "07:00", "08:30"),
    }
    for idea, expected in cases.items():
        d = plan(idea, TODAY)["draft"]
        assert (d["date"], d["start_time"], d["end_time"]) == expected, idea


def test_planner_free_and_time():
    r = plan("Free portrait walk in Hyderabad tomorrow at 6am for 8 people", TODAY)
    assert r["draft"]["fee"] == 0 and r["draft"]["start_time"] == "06:00" and r["draft"]["date"] == "2030-01-03"


def _good():
    return {"title": "Old City Walk", "description": "A relaxed street walk with tips and a group review.", "city": "Hyderabad",
            "location": "Charminar", "date": "2030-01-06", "start_time": "07:00", "end_time": "09:30", "style": "Street",
            "level": "Beginner", "capacity": 10, "fee": 100, "equipment": ""}


def test_safety_clear_and_never_mutates():
    draft = _good()
    before = dict(draft)
    result = review_draft(draft, TODAY)
    assert result["verdict"] == "clear" and result["can_publish"]
    assert draft == before


def test_safety_blocks_problems():
    d = _good() | {"capacity": 40, "end_time": "06:00", "date": "2020-01-01",
                   "description": "Call me on 9876543210. We will climb the fence into the restricted area."}
    r = review_draft(d, TODAY)
    messages = " ".join(f["message"] for f in r["flags"])
    assert r["verdict"] == "blocked" and not r["can_publish"]
    for needle in ("between 2 and 20", "after the start", "in the past", "phone number", "unsafe"):
        assert needle in messages


def test_safety_flags_missing_and_warns():
    d = _good() | {"location": "", "description": "Guaranteed to make you famous, pay via UPI to my number please."}
    r = review_draft(d, TODAY)
    assert any(f["field"] == "location" and f["severity"] == "block" for f in r["flags"])
    assert any(f["severity"] == "warn" for f in r["flags"])

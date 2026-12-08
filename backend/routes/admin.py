import json
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from database.local_store import connect
from routes.auth import admin_user
from routes.events import SELECT, device, to_event
from routes.hosts import host_stats
from schemas.auth import UserOut

router = APIRouter(prefix="/admin", tags=["admin"])
RESULTS = Path(__file__).resolve().parent.parent / "evaluations" / "results" / "latest.json"


class Denial(BaseModel):
    reason: str = Field(min_length=5, max_length=500)

    @field_validator("reason")
    @classmethod
    def require_nonblank_reason(cls, value: str) -> str:
        reason = value.strip()
        if len(reason) < 5:
            raise ValueError("Reason must contain at least 5 non-whitespace characters")
        return reason


@router.get("/events")
def all_events(
    status: Literal["", "pending_approval", "published", "rejected", "cancelled"] = "",
    _: UserOut = Depends(admin_user),
) -> dict:
    """Every walk in any state, walks awaiting review first, plus how many of each state there are.
    Each walk carries its host's details so the admin can check who is behind it before approving."""
    today = date.today().isoformat()
    with connect() as conn:
        counts = dict(conn.execute("SELECT event_status, COUNT(*) FROM events GROUP BY event_status").fetchall())
        sql = f"{SELECT} {'WHERE e.event_status = ?' if status else ''} ORDER BY e.event_status != 'pending_approval', e.event_date DESC, e.id DESC"
        rows = conn.execute(sql, (status,) if status else ()).fetchall()
        hosts = {hid: _host_details(conn, hid, today) for hid in {r["organizer_id"] for r in rows if r["organizer_id"]}}
    return {"counts": counts, "events": [{**to_event(r), "host": hosts.get(r["organizer_id"])} for r in rows]}


def _host_details(conn, user_id: int, today: str) -> dict | None:
    user = conn.execute("SELECT name, email, phone, created_at FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        return None
    prefs = conn.execute("SELECT preferences FROM user_preferences WHERE user_id = ?", (user_id,)).fetchone()
    p = json.loads(prefs["preferences"]) if prefs else {}
    reviews = dict(conn.execute("SELECT event_status, COUNT(*) FROM events WHERE organizer_id = ? GROUP BY event_status", (user_id,)).fetchall())
    return {
        "name": user["name"],
        "email": user["email"],
        "phone": user["phone"],
        "member_since": user["created_at"][:10],
        "city": (p.get("customLocation") if p.get("location") == "Other" else p.get("location")) or "",
        "experience": p.get("experience") or "",
        "camera": device(json.dumps(p)) if p else None,
        "stats": host_stats(conn, user_id, today),
        "walks_approved": reviews.get("published", 0),
        "walks_denied": reviews.get("rejected", 0),
    }


def _review(event_id: int, new_status: str, note: str | None) -> dict:
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT event_status, event_date FROM events WHERE id = ?", (event_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Event not found")
        current_status = row["event_status"]
        allowed_statuses = ("pending_approval",) if new_status == "published" else ("pending_approval", "published")
        if current_status not in allowed_statuses:
            raise HTTPException(status_code=409, detail="Only walks awaiting review or currently published can be denied")
        if new_status == "published" and row["event_date"] < date.today().isoformat():
            raise HTTPException(status_code=409, detail="This walk's date has passed, so it can't be approved")
        if new_status == "rejected" and current_status == "published":
            conn.execute(
                "UPDATE registrations SET booking_status = 'cancelled' "
                "WHERE event_id = ? AND booking_status IN ('confirmed', 'waitlisted')",
                (event_id,),
            )
        conn.execute("UPDATE events SET event_status = ?, review_note = ? WHERE id = ?", (new_status, note, event_id))
        updated = conn.execute(f"{SELECT} WHERE e.id = ?", (event_id,)).fetchone()
    return to_event(updated)


@router.post("/events/{event_id}/approve")
def approve(event_id: int, _: UserOut = Depends(admin_user)) -> dict:
    return _review(event_id, "published", None)


@router.post("/events/{event_id}/deny")
def deny(event_id: int, body: Denial, _: UserOut = Depends(admin_user)) -> dict:
    return _review(event_id, "rejected", body.reason)


@router.get("/logs")
def logs(agent: str | None = None, limit: int = Query(50, ge=1, le=200), _: UserOut = Depends(admin_user)) -> dict:
    """Read-only execution history. Per-agent totals come from every logged run."""
    with connect() as conn:
        totals = conn.execute(
            "SELECT agent_name, COUNT(*) AS runs, SUM(execution_status = 'success') AS ok, MAX(created_at) AS last_run "
            "FROM agent_logs GROUP BY agent_name ORDER BY agent_name"
        ).fetchall()
        sql = "SELECT id, agent_name, task, input_summary, output_summary, execution_status, created_at FROM agent_logs"
        args: list = []
        if agent:
            sql += " WHERE agent_name = ?"
            args.append(agent)
        rows = conn.execute(sql + " ORDER BY id DESC LIMIT ?", [*args, limit]).fetchall()
    return {
        "agents": [{"agent": t["agent_name"], "runs": t["runs"], "success": t["ok"] or 0, "last_run": t["last_run"]} for t in totals],
        "runs": [
            {"id": r["id"], "agent": r["agent_name"], "task": r["task"], "input": r["input_summary"],
             "output": r["output_summary"], "status": r["execution_status"], "created_at": r["created_at"]}
            for r in rows
        ],
    }


@router.get("/evaluations")
def evaluations(_: UserOut = Depends(admin_user)) -> dict:
    """Latest recorded pytest evaluation run, or an explicit 'not run' marker. Never estimated."""
    if not RESULTS.exists():
        return {"available": False}
    return {"available": True, **json.loads(RESULTS.read_text(encoding="utf-8"))}

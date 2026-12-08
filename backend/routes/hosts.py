"""Host profiles: a public page per user with their photo, stats and the walks they host."""

import json
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from database.local_store import connect
from routes.auth import current_user
from routes.events import SELECT, to_event
from routes.uploads import is_upload
from schemas.auth import UserOut

router = APIRouter(tags=["hosts"])


def host_stats(conn, user_id: int, today: str) -> dict:
    """Completed hosted walks and their attendance (confirmed places / capacity), plus past walks joined as a guest."""
    rows = conn.execute(
        """
        SELECT e.max_participants AS capacity,
               (SELECT COUNT(*) FROM registrations r WHERE r.event_id = e.id AND r.booking_status = 'confirmed') AS attendees
        FROM events e
        WHERE e.organizer_id = ? AND e.event_status = 'published' AND e.event_date < ?
        """,
        (user_id, today),
    ).fetchall()
    joined = conn.execute(
        """
        SELECT COUNT(*) FROM registrations r JOIN events e ON e.id = r.event_id
        WHERE r.user_id = ? AND r.booking_status = 'confirmed' AND e.event_date < ?
          AND e.event_status = 'published' AND COALESCE(e.organizer_id, 0) != ?
        """,
        (user_id, today, user_id),
    ).fetchone()[0]
    upcoming = conn.execute(
        "SELECT COUNT(*) FROM events WHERE organizer_id = ? AND event_status = 'published' AND event_date >= ?", (user_id, today)
    ).fetchone()[0]
    ratios = [min(r["attendees"] / r["capacity"], 1.0) for r in rows if r["capacity"]]
    return {
        "walks_hosted": len(rows),
        "upcoming_walks": upcoming,
        "walks_joined": joined,
        "attendance_score": round(sum(ratios) / len(ratios) * 5, 1) if ratios else None,
        "total_attendees": sum(r["attendees"] for r in rows),
    }


@router.get("/hosts/{user_id}")
def get_host(user_id: int) -> dict:
    today = date.today().isoformat()
    with connect() as conn:
        user = conn.execute("SELECT id, name, avatar_url, created_at FROM users WHERE id = ?", (user_id,)).fetchone()
        if user is None:
            raise HTTPException(status_code=404, detail="Host not found")
        prefs = conn.execute("SELECT preferences FROM user_preferences WHERE user_id = ?", (user_id,)).fetchone()
        walks = conn.execute(
            f"{SELECT} WHERE e.organizer_id = ? AND e.event_status = 'published' ORDER BY e.event_date, e.start_time", (user_id,)
        ).fetchall()
        stats = host_stats(conn, user_id, today)
    city = ""
    if prefs:
        p = json.loads(prefs["preferences"])
        city = p.get("customLocation") if p.get("location") == "Other" else p.get("location") or ""
    events = [to_event(r) for r in walks]
    return {
        "id": user["id"],
        "name": user["name"],
        "avatar": user["avatar_url"],
        "city": city or "",
        "member_since": user["created_at"][:10],
        "stats": stats,
        "upcoming": [e for e in events if e["date"] >= today],
        "past": sorted((e for e in events if e["date"] < today), key=lambda e: e["date"], reverse=True),
    }


class AvatarIn(BaseModel):
    avatar_url: str = Field(default="", max_length=200)


@router.put("/profile/avatar")
def set_avatar(body: AvatarIn, user: UserOut = Depends(current_user)) -> dict:
    url = body.avatar_url.strip()
    if url and not is_upload(url):
        raise HTTPException(status_code=422, detail="Upload the photo first, then save it as your profile photo.")
    with connect() as conn:
        conn.execute("UPDATE users SET avatar_url = ? WHERE id = ?", (url or None, user.id))
    return {"avatar": url or None}

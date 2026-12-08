import json
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from database.local_store import connect
from routes.auth import current_user, optional_user
from routes.uploads import is_upload
from schemas.auth import UserOut
from schemas.events import EventCreate

router = APIRouter(prefix="/events", tags=["events"])

SELECT = """
SELECT e.*, e.max_participants - COALESCE(
    (SELECT COUNT(*) FROM registrations r WHERE r.event_id = e.id AND r.booking_status = 'confirmed'), 0
) AS spots_left, host.avatar_url AS organizer_avatar
FROM events e LEFT JOIN users host ON host.id = e.organizer_id
"""

SORTS = {
    "date": "e.event_date, e.start_time",
    "price-asc": "e.registration_fee, e.event_date",
    "price-desc": "e.registration_fee DESC, e.event_date",
    "spots": "spots_left DESC, e.event_date",
}


def to_event(row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"],
        "city": row["city"],
        "location": row["exact_location"],
        "latitude": row["latitude"],
        "longitude": row["longitude"],
        "date": row["event_date"],
        "start_time": row["start_time"],
        "end_time": row["end_time"],
        "style": row["photography_style"],
        "level": row["experience_level"],
        "capacity": row["max_participants"],
        "spots_left": max(row["spots_left"], 0),
        "fee": row["registration_fee"],
        "equipment": row["equipment_recommendations"],
        "organizer": row["organizer_name"],
        "organizer_id": row["organizer_id"],
        "organizer_avatar": row["organizer_avatar"],
        "status": row["event_status"],
        "review_note": row["review_note"],
        "is_sample": bool(row["is_synthetic"]),
        "image": row["image_url"],
    }


def cover_photo(body: EventCreate, user_id: int) -> str | None:
    """The host's chosen photo if it is a real file in the Pictures folder or their own upload; otherwise the planner's pick."""
    from agents.planner import suggest_photos  # imported here: the agents import this module
    from agents.tools.photo_tools import is_picture

    if body.image_url and (is_picture(body.image_url) or is_upload(body.image_url)):
        return body.image_url
    if body.image_url:
        raise HTTPException(status_code=422, detail="That cover photo isn't available. Pick another or upload one.")
    picks = suggest_photos(body.title, body.location, body.description, body.city, body.style, user_id)["suggestions"]
    return picks[0]["url"] if picks else None


@router.get("")
def list_events(
    q: str = "",
    city: str = "",
    style: str = "",
    level: str = "",
    price: Literal["", "free", "paid"] = "",
    sort: Literal["date", "price-asc", "price-desc", "spots"] = "date",
    limit: int = Query(50, ge=1, le=100),
) -> dict:
    clauses = ["e.event_status = 'published'", "e.event_date >= ?"]
    args: list = [date.today().isoformat()]
    if q.strip():
        clauses.append("(e.title LIKE ? OR e.exact_location LIKE ? OR e.city LIKE ? OR e.photography_style LIKE ?)")
        args += [f"%{q.strip()}%"] * 4
    for column, value in (("e.city", city), ("e.photography_style", style), ("e.experience_level", level)):
        if value:
            clauses.append(f"{column} = ?")
            args.append(value)
    if price == "free":
        clauses.append("e.registration_fee = 0")
    elif price == "paid":
        clauses.append("e.registration_fee > 0")
    sql = f"{SELECT} WHERE {' AND '.join(clauses)} ORDER BY {SORTS[sort]} LIMIT ?"
    with connect() as conn:
        rows = conn.execute(sql, [*args, limit]).fetchall()
    return {"events": [to_event(r) for r in rows]}


@router.post("", status_code=201)
def create_event(body: EventCreate, user: UserOut = Depends(current_user)) -> dict:
    if body.end_time <= body.start_time:
        raise HTTPException(status_code=422, detail="End time must be after the start time")
    image = cover_photo(body, user.id)
    with connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO events (organizer_id, organizer_name, title, description, city, exact_location,
                event_date, start_time, end_time, photography_style, experience_level, max_participants,
                registration_fee, equipment_recommendations, image_url, event_status, is_synthetic)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending_approval', 0)
            """,
            (
                user.id, user.name, body.title, body.description, body.city, body.location,
                body.date.isoformat(), body.start_time.strftime("%H:%M"), body.end_time.strftime("%H:%M"),
                body.style, body.level, body.capacity, body.fee, body.equipment, image,
            ),
        )
        row = conn.execute(f"{SELECT} WHERE e.id = ?", (cursor.lastrowid,)).fetchone()
    return to_event(row)


@router.get("/mine")
def my_events(user: UserOut = Depends(current_user)) -> dict:
    with connect() as conn:
        rows = conn.execute(
            f"{SELECT} WHERE e.organizer_id = ? ORDER BY e.created_at DESC, e.id DESC", (user.id,)
        ).fetchall()
    return {"events": [to_event(r) for r in rows]}


@router.put("/{event_id}")
def update_event(event_id: int, body: EventCreate, user: UserOut = Depends(current_user)) -> dict:
    """The host edits one of their walks that hasn't happened yet. Existing bookings keep the price they paid."""
    from agents.tools.photo_tools import is_picture

    if body.end_time <= body.start_time:
        raise HTTPException(status_code=422, detail="End time must be after the start time")
    if body.image_url and not (is_picture(body.image_url) or is_upload(body.image_url)):
        raise HTTPException(status_code=422, detail="That cover photo isn't available. Pick another or upload one.")
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")  # bookings can't change between the capacity check and the update
        row = conn.execute("SELECT organizer_id, event_date, image_url, event_status FROM events WHERE id = ?", (event_id,)).fetchone()
        if row is None or row["organizer_id"] != user.id:
            raise HTTPException(status_code=404, detail="Event not found")
        if row["event_date"] < date.today().isoformat():
            raise HTTPException(status_code=409, detail="This walk has already taken place and can't be edited")
        confirmed = conn.execute(
            "SELECT COUNT(*) FROM registrations WHERE event_id = ? AND booking_status = 'confirmed'", (event_id,)
        ).fetchone()[0]
        if body.capacity < confirmed:
            raise HTTPException(
                status_code=409, detail=f"{confirmed} people are already confirmed, so capacity can't be lower than that"
            )
        conn.execute(
            """
            UPDATE events SET title = ?, description = ?, city = ?, exact_location = ?, event_date = ?,
                start_time = ?, end_time = ?, photography_style = ?, experience_level = ?, max_participants = ?,
                registration_fee = ?, equipment_recommendations = ?, image_url = ?
            WHERE id = ?
            """,
            (
                body.title, body.description, body.city, body.location, body.date.isoformat(),
                body.start_time.strftime("%H:%M"), body.end_time.strftime("%H:%M"), body.style, body.level,
                body.capacity, body.fee, body.equipment, body.image_url or row["image_url"], event_id,
            ),
        )
        # New places go to the waitlist, longest-waiting first.
        waiting = conn.execute(
            "SELECT id FROM registrations WHERE event_id = ? AND booking_status = 'waitlisted' "
            "ORDER BY registered_at, id LIMIT ?",
            (event_id, body.capacity - confirmed),
        ).fetchall()
        conn.executemany("UPDATE registrations SET booking_status = 'confirmed' WHERE id = ?", [(w["id"],) for w in waiting])
        if row["event_status"] == "rejected":
            # A denied walk that the host has changed goes back to the admin for another review.
            conn.execute("UPDATE events SET event_status = 'pending_approval', review_note = NULL WHERE id = ?", (event_id,))
        updated = conn.execute(f"{SELECT} WHERE e.id = ?", (event_id,)).fetchone()
    return to_event(updated)


@router.get("/{event_id}/attendees")
def attendees(event_id: int, viewer: UserOut | None = Depends(optional_user)) -> dict:
    """Who's going. Everyone sees confirmed people by first name and last initial; the host and the admin
    also get each guest's contact details (email, phone), their camera, when they booked, and the waitlist."""
    with connect() as conn:
        event = conn.execute("SELECT organizer_id, event_status FROM events WHERE id = ?", (event_id,)).fetchone()
        full = viewer is not None and event is not None and (viewer.id == event["organizer_id"] or viewer.role == "admin")
        if event is None or (event["event_status"] != "published" and not full):
            raise HTTPException(status_code=404, detail="Event not found")
        rows = conn.execute(
            "SELECT u.id, u.name, u.email, u.phone, u.avatar_url, p.preferences, r.booking_status, r.registered_at "
            "FROM registrations r JOIN users u ON u.id = r.user_id LEFT JOIN user_preferences p ON p.user_id = u.id "
            "WHERE r.event_id = ? AND r.booking_status != 'cancelled' ORDER BY r.registered_at, r.id",
            (event_id,),
        ).fetchall()

    def person(r) -> dict:
        if full:
            return {
                "id": r["id"], "name": r["name"], "avatar": r["avatar_url"], "registered_at": r["registered_at"],
                "email": r["email"], "phone": r["phone"], "device": device(r["preferences"]),
            }
        return {"id": r["id"], "name": short_name(r["name"]), "avatar": r["avatar_url"]}

    going = [person(r) for r in rows if r["booking_status"] == "confirmed"]
    waiting = [r for r in rows if r["booking_status"] == "waitlisted"]
    return {
        "full_view": full,
        "going": going,
        "waitlist_count": len(waiting),
        "waitlist": [person(r) for r in waiting] if full else [],
    }


def short_name(name: str) -> str:
    parts = name.split()
    return parts[0] if len(parts) < 2 else f"{parts[0]} {parts[-1][0]}."


def device(preferences: str | None) -> str | None:
    """The camera the guest named in onboarding, e.g. "Mirrorless (Sony A7 III)"."""
    if not preferences:
        return None
    p = json.loads(preferences)
    kind, model = (p.get("cameraType") or "").strip(), (p.get("cameraModel") or "").strip()
    return f"{kind} ({model})" if kind and model else kind or model or None


@router.get("/{event_id}")
def get_event(event_id: int, viewer: UserOut | None = Depends(optional_user)) -> dict:
    # Members only see published walks; the host and the admin can also open walks under review or denied.
    with connect() as conn:
        row = conn.execute(f"{SELECT} WHERE e.id = ?", (event_id,)).fetchone()
    visible = row is not None and (
        row["event_status"] == "published" or (viewer is not None and (viewer.role == "admin" or viewer.id == row["organizer_id"]))
    )
    if not visible:
        raise HTTPException(status_code=404, detail="Event not found")
    return to_event(row)

"""Discovery Agent tools. Plain, parameterised functions: no arbitrary SQL is ever
accepted from the model or the user."""

import json
from datetime import date

from database.local_store import connect
from routes.events import SELECT, to_event


def get_user_preferences(user_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT preferences FROM user_preferences WHERE user_id = ?", (user_id,)).fetchone()
    return json.loads(row["preferences"]) if row else None


def search_events(
    city: str = "",
    style: str = "",
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = 60,
) -> list[dict]:
    """Published, upcoming events only."""
    clauses = ["e.event_status = 'published'", "e.event_date >= ?"]
    args: list = [(date_from or date.today()).isoformat()]
    if date_to:
        clauses.append("e.event_date <= ?")
        args.append(date_to.isoformat())
    if city:
        clauses.append("e.city = ? COLLATE NOCASE")
        args.append(city)
    if style:
        clauses.append("e.photography_style = ?")
        args.append(style)
    sql = f"{SELECT} WHERE {' AND '.join(clauses)} ORDER BY e.event_date, e.start_time LIMIT ?"
    with connect() as conn:
        rows = conn.execute(sql, [*args, limit]).fetchall()
    return [to_event(r) for r in rows]


def filter_events(
    events: list[dict], free_only: bool = False, paid_only: bool = False, min_spots: int = 0, levels: set[str] | None = None
) -> list[dict]:
    kept = []
    for event in events:
        if free_only and event["fee"] > 0:
            continue
        if paid_only and event["fee"] == 0:
            continue
        if event["spots_left"] < min_spots:
            continue
        if levels and event["level"] not in levels:
            continue
        kept.append(event)
    return kept


def get_event(event_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute(f"{SELECT} WHERE e.id = ? AND e.event_status = 'published'", (event_id,)).fetchone()
    return to_event(row) if row else None


def check_event_availability(event_id: int) -> dict | None:
    """Authoritative seat count straight from the database."""
    with connect() as conn:
        row = conn.execute(f"{SELECT} WHERE e.id = ? AND e.event_status = 'published'", (event_id,)).fetchone()
    if row is None:
        return None
    event = to_event(row)
    return {"event_id": event_id, "capacity": event["capacity"], "spots_left": event["spots_left"], "full": event["spots_left"] == 0}


STYLE_RULES = {
    "Street": "Ask before photographing people up close, and respect anyone who says no.",
    "Portrait": "Get consent from every subject; share photos only with their permission.",
    "Wildlife": "Keep your distance and stay quiet; never bait, chase or feed animals or birds.",
    "Nature": "Stay on marked paths and leave no trace: carry back everything you bring.",
    "Architecture": "Follow site rules on tripods and photography; some areas may be restricted.",
    "Travel": "Respect local customs and ask before photographing inside shops or homes.",
    "Night": "Stay with the group after dark and keep your phone charged.",
    "Landscape": "Keep clear of edges and slopes; safety comes before the shot.",
}


def host_guidelines(event: dict) -> list[str]:
    """Rules the host sets for the walk. Until hosts can write their own, these come from the event's details."""
    rules = [
        f"Arrive 10–15 minutes before {event['start_time']} at {event['location']}; the group leaves on time.",
        STYLE_RULES.get(event["style"], STYLE_RULES["Street"]),
        "Stay with the group and follow the host's directions at crossings and crowded spots.",
    ]
    text = f"{event['title']} {event['location']} {event['equipment']}".lower()
    if any(w in text for w in ("temple", "mosque", "church", "dargah", "modest")):
        rules.append("Dress modestly, remove footwear where required, and no flash inside places of worship.")
    if "tripod" in text and event["style"] != "Architecture":
        rules.append("Keep tripods out of walkways so others can pass.")
    if event["fee"] > 0:
        rules.append(f"The ₹{event['fee']} fee is paid to the host; cancel in My bookings if your plans change.")
    else:
        rules.append("Free walk: if you can't make it, please cancel so someone on the waitlist gets your place.")
    return rules


def cities_with_events() -> list[str]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT DISTINCT city FROM events WHERE event_status = 'published' AND event_date >= ? ORDER BY city",
            (date.today().isoformat(),),
        ).fetchall()
    return [r["city"] for r in rows]

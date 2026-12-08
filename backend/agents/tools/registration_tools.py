"""Registration tools: the only code that writes bookings.

Every write runs in one immediate transaction so seats can't be oversold, and callers
get the booking back by re-reading the database row, never from assumptions."""

from datetime import date

from database.local_store import connect

BOOKING_SELECT = """
SELECT r.id, r.booking_status, r.payment_status, r.amount, r.registered_at,
       e.id AS event_id, e.title, e.city, e.exact_location, e.event_date, e.start_time, e.photography_style,
       e.is_synthetic, e.image_url
FROM registrations r JOIN events e ON e.id = r.event_id
"""


class RegistrationError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def to_booking(row) -> dict:
    return {
        "id": row["id"],
        "status": row["booking_status"],
        "payment_status": row["payment_status"],
        "amount": row["amount"],
        "registered_at": row["registered_at"],
        "event": {
            "id": row["event_id"],
            "title": row["title"],
            "city": row["city"],
            "location": row["exact_location"],
            "date": row["event_date"],
            "start_time": row["start_time"],
            "style": row["photography_style"],
            "is_sample": bool(row["is_synthetic"]),
            "image": row["image_url"],
        },
        "past": row["event_date"] < date.today().isoformat(),
    }


def check_registration(event_id: int, user_id: int) -> dict:
    """Read-only: can this user register, and what would happen? Writes nothing."""
    with connect() as conn:
        event = conn.execute(
            "SELECT id, title, max_participants, registration_fee, event_date, event_status FROM events WHERE id = ?",
            (event_id,),
        ).fetchone()
        if event is None or event["event_status"] != "published":
            raise RegistrationError(404, "Event not found")
        confirmed = conn.execute(
            "SELECT COUNT(*) FROM registrations WHERE event_id = ? AND booking_status = 'confirmed'", (event_id,)
        ).fetchone()[0]
        existing = conn.execute(
            "SELECT booking_status FROM registrations WHERE event_id = ? AND user_id = ? AND booking_status != 'cancelled'",
            (event_id, user_id),
        ).fetchone()
    spots_left = max(event["max_participants"] - confirmed, 0)
    past = event["event_date"] < date.today().isoformat()
    reason = None
    if past:
        reason = "This event has already taken place."
    elif existing:
        reason = f"You already have a {existing['booking_status']} booking for this event."
    return {
        "event_id": event["id"],
        "title": event["title"],
        "can_register": reason is None,
        "reason": reason,
        "spots_left": spots_left,
        "would_be": "confirmed" if spots_left > 0 else "waitlisted",
        "fee": event["registration_fee"],
        "payment": "not_required" if event["registration_fee"] == 0 else "demo_pending",
    }


def create_booking(event_id: int, user_id: int) -> dict:
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")  # serialise writers so capacity can't be oversold
        event = conn.execute(
            "SELECT id, max_participants, registration_fee, event_date, event_status FROM events WHERE id = ?",
            (event_id,),
        ).fetchone()
        if event is None or event["event_status"] != "published":
            raise RegistrationError(404, "Event not found")
        if event["event_date"] < date.today().isoformat():
            raise RegistrationError(409, "This event has already taken place")
        existing = conn.execute(
            "SELECT id, booking_status FROM registrations WHERE event_id = ? AND user_id = ?", (event_id, user_id)
        ).fetchone()
        if existing and existing["booking_status"] != "cancelled":
            raise RegistrationError(409, "You are already registered for this event")
        confirmed = conn.execute(
            "SELECT COUNT(*) FROM registrations WHERE event_id = ? AND booking_status = 'confirmed'", (event_id,)
        ).fetchone()[0]
        status = "confirmed" if confirmed < event["max_participants"] else "waitlisted"
        fee = event["registration_fee"]
        payment = "not_required" if fee == 0 else "demo_pending"
        if existing:
            conn.execute(
                "UPDATE registrations SET booking_status = ?, payment_status = ?, amount = ?, "
                "registered_at = CURRENT_TIMESTAMP WHERE id = ?",
                (status, payment, fee, existing["id"]),
            )
            booking_id = existing["id"]
        else:
            booking_id = conn.execute(
                "INSERT INTO registrations (event_id, user_id, booking_status, payment_status, amount) "
                "VALUES (?, ?, ?, ?, ?)",
                (event_id, user_id, status, payment, fee),
            ).lastrowid
    return get_booking(booking_id, user_id)


def get_booking(booking_id: int, user_id: int) -> dict:
    """Re-read a booking from the database; used to verify a write before reporting it."""
    with connect() as conn:
        row = conn.execute(f"{BOOKING_SELECT} WHERE r.id = ? AND r.user_id = ?", (booking_id, user_id)).fetchone()
    if row is None:
        raise RegistrationError(404, "Booking not found")
    return to_booking(row)


def list_bookings(user_id: int) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(f"{BOOKING_SELECT} WHERE r.user_id = ? ORDER BY e.event_date, e.start_time", (user_id,)).fetchall()
    return [to_booking(r) for r in rows]


def cancel_booking(booking_id: int, user_id: int) -> dict:
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        booking = conn.execute(
            "SELECT id, event_id, booking_status FROM registrations WHERE id = ? AND user_id = ?", (booking_id, user_id)
        ).fetchone()
        if booking is None:
            raise RegistrationError(404, "Booking not found")
        if booking["booking_status"] == "cancelled":
            raise RegistrationError(409, "This booking is already cancelled")
        conn.execute("UPDATE registrations SET booking_status = 'cancelled' WHERE id = ?", (booking_id,))
        if booking["booking_status"] == "confirmed":
            # Free seat goes to the longest-waiting person.
            next_up = conn.execute(
                "SELECT id FROM registrations WHERE event_id = ? AND booking_status = 'waitlisted' "
                "ORDER BY registered_at, id LIMIT 1",
                (booking["event_id"],),
            ).fetchone()
            if next_up:
                conn.execute("UPDATE registrations SET booking_status = 'confirmed' WHERE id = ?", (next_up["id"],))
    return get_booking(booking_id, user_id)

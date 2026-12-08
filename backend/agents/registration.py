"""Registration Agent: checks availability, books, waitlists and cancels.

It is fully deterministic (no LLM). A success message is only produced from a booking row
that was re-read from the database after the write, so it can never claim a booking or
payment that did not happen. Payments are simulated; no money is ever taken."""

from agents.runlog import log_run
from agents.tools.registration_tools import (
    RegistrationError,
    cancel_booking,
    check_registration,
    create_booking,
)

AGENT_NAME = "Registration Agent"


def _message(booking: dict) -> str:
    title = booking["event"]["title"]
    if booking["status"] == "confirmed":
        base = f"Your spot for \u201c{title}\u201d is confirmed."
    elif booking["status"] == "waitlisted":
        base = f"\u201c{title}\u201d is full, so you are on the waitlist. You will be confirmed automatically if a spot opens."
    else:
        return f"Your booking for \u201c{title}\u201d is cancelled."
    if booking["payment_status"] == "demo_pending":
        base += f" Demo payment of \u20b9{booking['amount']} is pending; no real payment is taken."
    return base


def check(user_id: int, event_id: int) -> dict:
    try:
        result = check_registration(event_id, user_id)
        log_run(AGENT_NAME, "check", f"event {event_id}", f"can_register={result['can_register']} spots={result['spots_left']}", True, user_id)
        return {"agent": AGENT_NAME, **result}
    except RegistrationError as exc:
        log_run(AGENT_NAME, "check", f"event {event_id}", exc.detail, False, user_id)
        raise


def register(user_id: int, event_id: int) -> dict:
    try:
        booking = create_booking(event_id, user_id)
        log_run(AGENT_NAME, "register", f"event {event_id}", f"booking {booking['id']} {booking['status']}", True, user_id)
        return {**booking, "agent": AGENT_NAME, "message": _message(booking)}
    except RegistrationError as exc:
        log_run(AGENT_NAME, "register", f"event {event_id}", f"rejected: {exc.detail}", False, user_id)
        raise


def cancel(user_id: int, booking_id: int) -> dict:
    try:
        booking = cancel_booking(booking_id, user_id)
        log_run(AGENT_NAME, "cancel", f"booking {booking_id}", "cancelled", True, user_id)
        return {**booking, "agent": AGENT_NAME, "message": _message(booking)}
    except RegistrationError as exc:
        log_run(AGENT_NAME, "cancel", f"booking {booking_id}", f"rejected: {exc.detail}", False, user_id)
        raise

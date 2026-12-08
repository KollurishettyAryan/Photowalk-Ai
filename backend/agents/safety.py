"""Trust & Safety Agent: reviews an event draft and reports flags.

It is deliberately read-only. It never edits, corrects or publishes a draft; it only says what
looks missing, inconsistent, misleading, unsafe or privacy-invasive so the organizer can decide."""

import re
from datetime import date, time

from agents.runlog import log_run
from schemas.events import LEVELS, STYLES

AGENT_NAME = "Trust & Safety Agent"

REQUIRED = ("title", "description", "city", "location", "date", "start_time", "end_time", "style", "level", "capacity", "fee")

INAPPROPRIATE = re.compile(r"\b(nude|nudity|naked|explicit|nsfw|sexy|erotic|boudoir)\b", re.I)
UNSAFE = re.compile(
    r"(trespass|private property|restricted area|no permission|without permission|"
    r"sneak (in|into)|climb (the )?(fence|wall|building|rooftop)|rooftop|fly (a )?drone|"
    r"alone at night|shoot strangers without|hidden camera|secretly (photograph|shoot|film))",
    re.I,
)
MISLEADING = re.compile(r"(guaranteed|100% |get famous|become famous|earn money|make money|sure[- ]shot|no risk|free gift|\bwin\b)", re.I)
OFF_PLATFORM = re.compile(r"(whatsapp|telegram|upi|gpay|google pay|paytm|bank transfer|pay (me )?(directly|in cash)|dm me)", re.I)
PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def _flag(severity: str, field: str, message: str) -> dict:
    return {"severity": severity, "field": field, "message": message}


def _present(value) -> bool:
    return value is not None and str(value).strip() != ""


def _as_time(value) -> time | None:
    if isinstance(value, time):
        return value
    try:
        return time.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _as_date(value) -> date | None:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def review_draft(draft: dict, today: date | None = None) -> dict:
    today = today or date.today()
    flags: list[dict] = []

    for field in REQUIRED:
        if not _present(draft.get(field)):
            flags.append(_flag("block", field, f"{field.replace('_', ' ').capitalize()} is missing."))

    text = f"{draft.get('title') or ''} {draft.get('description') or ''} {draft.get('location') or ''} {draft.get('equipment') or ''}"
    if INAPPROPRIATE.search(text):
        flags.append(_flag("block", "description", "Contains content that may not meet community guidelines."))
    if UNSAFE.search(text):
        flags.append(_flag("block", "description", "Mentions a potentially unsafe or unauthorised activity (e.g. restricted access, drones, trespassing)."))
    if MISLEADING.search(text):
        flags.append(_flag("warn", "description", "Contains promotional or guarantee-style wording that may mislead participants."))
    if OFF_PLATFORM.search(text):
        flags.append(_flag("warn", "description", "Mentions contact or payment outside the platform; payments and bookings stay on PhotoWalk."))
    if PHONE.search(text) or EMAIL.search(text):
        flags.append(_flag("block", "description", "Contains a personal phone number or email address. Remove it to protect privacy."))

    if _present(draft.get("style")) and draft["style"] not in STYLES:
        flags.append(_flag("block", "style", "Photography style is not one of the supported styles."))
    if _present(draft.get("level")) and draft["level"] not in LEVELS:
        flags.append(_flag("block", "level", "Experience level is not one of the supported levels."))

    capacity = draft.get("capacity")
    if _present(capacity):
        try:
            cap = int(capacity)
            if cap < 2 or cap > 20:
                flags.append(_flag("block", "capacity", "Group size must be between 2 and 20 people for a safe, manageable walk."))
        except (TypeError, ValueError):
            flags.append(_flag("block", "capacity", "Group size must be a whole number."))

    fee = draft.get("fee")
    if _present(fee):
        try:
            amount = int(fee)
            if amount < 0:
                flags.append(_flag("block", "fee", "Fee can't be negative."))
            elif amount > 2000:
                flags.append(_flag("warn", "fee", "This fee is unusually high for a community photo walk. Please confirm it."))
        except (TypeError, ValueError):
            flags.append(_flag("block", "fee", "Fee must be a number."))

    when = _as_date(draft.get("date")) if _present(draft.get("date")) else None
    if _present(draft.get("date")) and when is None:
        flags.append(_flag("block", "date", "Date is not valid."))
    elif when and when < today:
        flags.append(_flag("block", "date", "The event date is in the past."))

    start, end = _as_time(draft.get("start_time")), _as_time(draft.get("end_time"))
    if start and end:
        if end <= start:
            flags.append(_flag("block", "end_time", "End time must be after the start time."))
        elif (end.hour * 60 + end.minute) - (start.hour * 60 + start.minute) > 480:
            flags.append(_flag("warn", "end_time", "The walk is longer than 8 hours. Check that this is intended."))
    if start and (start.hour >= 22 or start.hour < 5):
        flags.append(_flag("warn", "start_time", "Very late or early start. Consider group safety and travel home."))

    description = str(draft.get("description") or "")
    if description.strip() and len(description.strip()) < 30:
        flags.append(_flag("warn", "description", "Description is very short; participants need to know what to expect."))

    blocks = [f for f in flags if f["severity"] == "block"]
    verdict = "blocked" if blocks else "needs_review" if flags else "clear"
    return {"agent": AGENT_NAME, "verdict": verdict, "flags": flags, "can_publish": verdict != "blocked"}


def run(draft: dict, user_id: int | None = None) -> dict:
    try:
        result = review_draft(draft)
        log_run(AGENT_NAME, "review", str(draft.get("title") or "untitled draft"), f"{result['verdict']} ({len(result['flags'])} flags)", True, user_id)
        return result
    except Exception as exc:
        log_run(AGENT_NAME, "review", str(draft.get("title") or "untitled draft"), f"error: {exc}", False, user_id)
        raise

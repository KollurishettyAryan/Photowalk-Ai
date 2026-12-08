"""Conversational layer for the assistant: turns verified data into natural replies.

Every fact in a reply comes from the database or the specialist agents. This module only
decides how to say it (varied, human wording), answers questions about a specific walk, and
runs the confirm-then-book flow. Nothing is booked unless the user explicitly confirms."""

import random
import re
from datetime import datetime

from pydantic import ValidationError

from agents import llm
from agents.prompts import CONCIERGE
from agents.tools.discovery_tools import cities_with_events, get_event, host_guidelines, search_events
from database.local_store import connect
from schemas.auth import PhoneIn

AFFIRM = re.compile(
    r"^\W*(yes|yep|yeah|yup|sure|ok|okay|confirm|confirmed|go ahead|do it|please do|book it|book me|reserve it|reserve me|"
    r"sounds good|let'?s do it|proceed|absolutely|definitely)\b",
    re.I,
)
NEGATIVE = re.compile(r"^\W*(no|nope|nah|not now|don'?t|do not|cancel that|never ?mind|stop|maybe later|not yet)\b", re.I)
GREETING = re.compile(r"^\W*(hi|hello|hey|hiya|good (morning|afternoon|evening)|yo)\b", re.I)
THANKS = re.compile(r"\b(thanks|thank you|thx|cheers|appreciate it)\b", re.I)
PHONE_IN_TEXT = re.compile(r"\+?\d[\d\s\-().]{8,18}\d")

_pick = random.choice


def fmt_date(iso: str) -> str:
    day = datetime.strptime(iso, "%Y-%m-%d")
    return f"{day.strftime('%A')}, {day.day} {day.strftime('%B')}"


def fmt_time(hhmm: str) -> str:
    moment = datetime.strptime(hhmm[:5], "%H:%M")
    return f"{moment.hour % 12 or 12}:{moment.minute:02d} {'AM' if moment.hour < 12 else 'PM'}"


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:] if text and not text[:2].isupper() else text


def fee_text(event: dict) -> str:
    return "free to join" if event["fee"] == 0 else f"\u20b9{event['fee']} to join"


def spots_text(event: dict) -> str:
    left = event["spots_left"]
    if left == 0:
        return "it's currently full, though you can join the waitlist"
    return f"only {left} place{'s' if left != 1 else ''} left" if left <= 3 else f"{left} places still open"


# ---- finding the walk the user is talking about ---------------------------------------------

def find_event_in_text(message: str) -> int | None:
    """The upcoming walk the message names by title, or None. Ambiguous matches return None."""
    text = re.sub(r"[^a-z0-9 ]+", " ", message.lower())
    text = f" {re.sub(r' +', ' ', text)} "
    events = search_events(limit=200)
    exact = [e for e in events if f" {re.sub(r'[^a-z0-9 ]+', ' ', e['title'].lower()).strip()} " in text]
    if exact:
        longest = max(len(e["title"]) for e in exact)
        best = [e for e in exact if len(e["title"]) == longest]
        return best[0]["id"] if len(best) == 1 else None
    return None


# ---- questions about one walk ----------------------------------------------------------------

TOPICS = [
    ("when", r"\b(when|what time|start|begin|end|finish|duration|how long|date|day|schedule|timing)\b"),
    ("where", r"\b(where|meet|meeting|location|address|venue|place is|reach|directions|city)\b"),
    ("cost", r"\b(cost|price|fee|fees|how much|free|pay|paid|charge|ticket|payment)\b"),
    ("spots", r"\b(spots?|seats?|places?|capacity|full|available|availability|vacan\w+|how many|waitlist|slots?)\b"),
    ("level", r"\b(level|beginner|beginners|experience|suitable|difficulty|newbie|skill)\b"),
    ("host", r"\b(host|organi[sz]er|organi[sz]ed|who is|who's|led by|run by|conducting)\b"),
    ("rules", r"\b(rules?|guidelines?|policy|etiquette|dress|allowed|restrictions?|instructions?|do'?s)\b"),
    ("about", r"\b(about|details?|tell me|describe|overview|summary|what is|what's|info|information|know more)\b"),
]
EVENT_QUESTION = re.compile("|".join(p for _, p in TOPICS), re.I)
GEAR_QUESTION = re.compile(r"\b(bring|carry|pack|gear|equipment|lens|lenses|settings?|iso|aperture|shutter|tips?|exposure|camera)\b", re.I)


def is_event_question(message: str) -> bool:
    return bool(EVENT_QUESTION.search(message)) and not GEAR_QUESTION.search(message)


def event_overview(event: dict) -> str:
    return (
        f"\u201c{event['title']}\u201d is a {event['level'].lower()}-level {event['style'].lower()} walk in {event['city']}, "
        f"on {fmt_date(event['date'])} from {fmt_time(event['start_time'])} to {fmt_time(event['end_time'])}. "
        f"You'll meet at {event['location']}. It's {fee_text(event)}, hosted by {event['organizer']}, and {spots_text(event)}."
    )


def answer_event_question(event: dict, message: str, prefs: dict | None) -> str:
    topics = [name for name, pattern in TOPICS if re.search(pattern, message, re.I)]
    title = f"\u201c{event['title']}\u201d"
    parts: list[str] = []
    if "about" in topics or not topics:
        parts.append(event_overview(event))
        if event.get("description"):
            parts.append(event["description"].strip())
        return " ".join(parts)
    if "when" in topics:
        parts.append(f"{title} is on {fmt_date(event['date'])}, from {fmt_time(event['start_time'])} to {fmt_time(event['end_time'])}.")
    if "where" in topics:
        parts.append(f"You'll meet at {event['location']}, {event['city']}.")
    if "cost" in topics:
        parts.append(
            "It's completely free to join." if event["fee"] == 0
            else f"The fee is \u20b9{event['fee']}, paid to the host. In this demo no real payment is taken."
        )
    if "spots" in topics:
        parts.append(
            f"There are {event['spots_left']} of {event['capacity']} places open." if event["spots_left"]
            else f"All {event['capacity']} places are taken, but you can join the waitlist."
        )
    if "level" in topics:
        line = f"It's pitched at {event['level']} level."
        mine = (prefs or {}).get("experience")
        if mine:
            line += f" You've told me you're {mine.lower()}, so " + (
                "it should suit you well." if mine == event["level"] else "keep that in mind when deciding."
            )
        parts.append(line)
    if "host" in topics:
        parts.append(f"It's hosted by {event['organizer']}.")
    if "rules" in topics:
        parts.append("The host asks for a few things: " + " ".join(host_guidelines(event)[:4]))
    return " ".join(parts)


# ---- discovery replies -------------------------------------------------------------------------

def discovery_reply(found: dict, want_book: bool) -> str:
    recs, city = found["recommendations"], found.get("city")
    if not recs:
        others = [c for c in cities_with_events() if c != city]
        where = f" in {city}" if city else ""
        if others:
            return _pick([
                f"I couldn't find any upcoming walks{where} right now. There are walks coming up in {', '.join(others)}, though. Want me to look there?",
                f"Nothing is scheduled{where} at the moment, but {', '.join(others)} have walks coming up. Should I check those?",
            ])
        return f"There aren't any upcoming walks{where} right now. Check back soon, or host one yourself!"

    top = recs[0]["event"]
    n = len(recs)
    where = f" in {city}" if city else ""
    opener = _pick([
        f"I found {n} walk{'s' if n != 1 else ''}{where}, and \u201c{top['title']}\u201d looks like the best fit for you." if n > 1
        else f"There's one walk{where} that fits: \u201c{top['title']}\u201d.",
        f"Here's what I'd go for: \u201c{top['title']}\u201d." if n > 1 else f"I've got just the one for you: \u201c{top['title']}\u201d.",
    ])
    detail = (
        f" It's a {top['level'].lower()}-level {top['style'].lower()} walk starting at {top['location']} on "
        f"{fmt_date(top['date'])} at {fmt_time(top['start_time'])}, {fee_text(top)}, and {spots_text(top)}."
    )
    reasons = recs[0]["reasons"]
    why = f" I picked it because {_lower_first(reasons[0])}." if reasons else ""
    also = ""
    if n > 1:
        names = [f"\u201c{r['event']['title']}\u201d ({fmt_date(r['event']['date']).split(',')[1].strip()})" for r in recs[1:3]]
        also = " You might also like " + " and ".join(names) + "."
    if want_book:
        close = _pick([" Shall I book it for you?", " Want me to reserve a spot there?"]) if n == 1 else " Tell me which one you'd like and I'll set up the booking."
    else:
        close = _pick([" Want more details, or should I book it for you?", " I can tell you more about it or book a spot if you like.", " Shall I get you the full details?"])
    return opener + detail + why + also + close


# ---- booking flow --------------------------------------------------------------------------------

def booking_offer(event: dict, check: dict, has_phone: bool) -> str:
    """Details shown before anything is booked. Mirrors what the Reserve button would do."""
    head = event_overview(event)
    if not check["can_register"]:
        return f"{check['reason']} {_pick(['Anything else you want to know about it?', 'Happy to help with something else.'])}"
    seat = (
        "It's full, so I'd add you to the waitlist, and you'd only be confirmed if a spot opens up."
        if check["would_be"] == "waitlisted" else "There's space for you."
    )
    phone = "" if has_phone else " I'll also need a phone number the host can reach you on."
    return f"{head} {seat}{phone} I haven't booked anything yet. Say \u201cyes\u201d (or tap Confirm booking) and I'll lock it in."


def user_profile_row(user_id: int) -> dict:
    with connect() as conn:
        row = conn.execute("SELECT name, phone FROM users WHERE id = ?", (user_id,)).fetchone()
    return {"name": (row["name"] if row else "") or "", "phone": row["phone"] if row else None}


def parse_phone(message: str) -> str | None:
    found = PHONE_IN_TEXT.search(message)
    if not found:
        return None
    try:
        return PhoneIn(phone=found.group(0)).phone
    except ValidationError:
        return None


def smalltalk(message: str, name: str) -> str | None:
    first = name.split(" ")[0] if name else ""
    if GREETING.search(message) and len(message) < 40:
        return _pick([
            f"Hey{' ' + first if first else ''}! What are you in the mood for: finding a walk, camera advice, or planning your own?",
            f"Hi{' ' + first if first else ''}! I can find walks, answer questions about them, book a spot, or help you plan one. What would you like?",
        ])
    if THANKS.search(message) and len(message) < 60:
        return _pick(["Anytime! Let me know if you want anything else.", "You're welcome! Happy shooting.", "Glad I could help. Ask away if anything else comes up."])
    return None


def decline_reply() -> str:
    return _pick([
        "No problem, I haven't booked anything. Want me to look at other walks?",
        "Okay, nothing is booked. Tell me if you'd like to see other options.",
    ])


def clarify_reply() -> str:
    return _pick([
        "I'm not sure I caught that. I can find walks (try \u201cbeginner street walks in Bangalore this weekend\u201d), answer questions about a walk, book a spot, or give camera tips. What would you like?",
        "Could you say a bit more? For example, ask me for walks in your city, questions about a specific walk, or what to carry for a night shoot.",
    ])


def polish(draft: str, question: str) -> str:
    """Optionally let the model smooth the wording. Kept only if it adds no new facts and drops none."""
    if len(draft) < 40 or not llm.polish_enabled():
        return draft
    text = llm.complete(CONCIERGE, f"Question: {question}\nDraft reply: {draft}", max_tokens=220)
    if not text or len(text) < 30:
        return draft
    numbers = lambda s: sorted(re.findall(r"\d+", s))  # noqa: E731
    quoted = re.findall(r"\u201c([^\u201d]+)\u201d", draft)
    if numbers(text) != numbers(draft) or any(q.lower() not in text.lower() for q in quoted) or "\n" in text.strip():
        return draft
    return text.strip()

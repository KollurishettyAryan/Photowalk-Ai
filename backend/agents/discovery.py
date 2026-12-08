"""Discovery Agent: finds and ranks photo walks for a photographer.

The LLM only helps interpret free text; filtering, ranking and availability come from
deterministic tools, so the agent can never invent an event or a seat count."""

import re
from datetime import date, timedelta

from agents import llm
from agents.prompts import DISCOVERY, MATCH
from agents.runlog import log_run
from agents.tools.discovery_tools import (
    check_event_availability,
    cities_with_events,
    filter_events,
    get_event,
    get_user_preferences,
    host_guidelines,
    search_events,
)
from schemas.events import LEVELS, STYLES

AGENT_NAME = "Discovery Agent"
LEVEL_ORDER = ["Beginner", "Intermediate", "Advanced", "Professional"]

CITY_ALIASES = {
    "bangalore": "Bangalore", "bengaluru": "Bangalore", "hyderabad": "Hyderabad", "chennai": "Chennai",
    "mumbai": "Mumbai", "delhi": "Delhi", "new delhi": "Delhi", "pune": "Pune",
}
STYLE_WORDS = {
    "street": "Street", "nature": "Nature", "wildlife": "Wildlife", "birds": "Wildlife", "portrait": "Portrait",
    "portraits": "Portrait", "architecture": "Architecture", "architectural": "Architecture", "travel": "Travel",
    "night": "Night", "landscape": "Landscape", "landscapes": "Landscape",
}
LEVEL_WORDS = {
    "beginner": "Beginner", "beginners": "Beginner", "newbie": "Beginner", "intermediate": "Intermediate",
    "advanced": "Advanced", "professional": "Professional", "pro": "Professional",
}
GROUP_RANGES = {"Small": (2, 5), "Medium": (6, 10), "Large": (11, 20)}


def _find(words: dict[str, str], text: str) -> str | None:
    for word, value in words.items():
        if re.search(rf"\b{re.escape(word)}\b", text):
            return value
    return None


def parse_intent(query: str, today: date | None = None) -> dict:
    """Rule-based request parsing. Returns only what the text actually states."""
    today = today or date.today()
    text = query.lower()
    intent: dict = {"city": _find(CITY_ALIASES, text), "style": _find(STYLE_WORDS, text), "level": _find(LEVEL_WORDS, text)}
    intent["free"] = True if re.search(r"\bfree\b", text) else None
    intent["date_from"] = intent["date_to"] = None
    if "weekend" in text:
        start = today if today.weekday() >= 5 else today + timedelta(days=5 - today.weekday())
        intent["date_from"], intent["date_to"] = start, start + timedelta(days=6 - start.weekday())
    elif "tomorrow" in text:
        intent["date_from"] = intent["date_to"] = today + timedelta(days=1)
    elif re.search(r"\btoday\b", text):
        intent["date_from"] = intent["date_to"] = today
    elif "next week" in text:
        start = today + timedelta(days=7 - today.weekday())
        intent["date_from"], intent["date_to"] = start, start + timedelta(days=6)
    elif "this week" in text:
        intent["date_from"], intent["date_to"] = today, today + timedelta(days=6 - today.weekday())
    return intent


def _llm_fill(query: str, intent: dict) -> bool:
    """Let the model fill gaps, accepting only values from our whitelists."""
    data = llm.complete_json(DISCOVERY, f"Request: {query}")
    if not data:
        return False
    used = False
    city = CITY_ALIASES.get(str(data.get("city") or "").lower())
    style = str(data.get("style") or "").title()
    level = str(data.get("level") or "").title()
    if city and not intent["city"]:
        intent["city"], used = city, True
    if style in STYLES and not intent["style"]:
        intent["style"], used = style, True
    if level in LEVELS and not intent["level"]:
        intent["level"], used = level, True
    return used


def _profile_city(prefs: dict | None) -> str | None:
    if not prefs:
        return None
    place = prefs.get("customLocation") if prefs.get("location") == "Other" else prefs.get("location")
    return CITY_ALIASES.get((place or "").strip().lower()) or ((place or "").strip().title() or None)


def _score(event: dict, intent: dict, prefs: dict | None) -> tuple[int, list[str]]:
    score, reasons = 10, []
    style = event["style"]
    if intent["style"] and style == intent["style"]:
        score += 35
        reasons.append(f"{style} photography, as you asked")
    elif prefs and style in prefs.get("interests", []):
        score += 35
        reasons.append(f"{style} is one of your interests")

    wanted = intent["level"] or (prefs or {}).get("experience")
    if wanted in LEVEL_ORDER:
        gap = LEVEL_ORDER.index(event["level"]) - LEVEL_ORDER.index(wanted)
        if gap == 0:
            score += 25
            reasons.append(f"Pitched at {event['level']} level, matching yours" if not intent["level"] else f"{event['level']}-friendly")
        elif gap == -1:
            score += 15
            reasons.append("A comfortable level for your experience")
        elif gap == 1:
            score += 5
            reasons.append("A step up from your level, a good stretch")

    budget = (prefs or {}).get("budget")
    if event["fee"] == 0 and (intent["free"] or budget == "Free events"):
        score += 10
        reasons.append("Free to join")
    elif event["fee"] > 0 and budget == "Paid events":
        score += 10
        reasons.append(f"Paid event (₹{event['fee']}), as you prefer")

    size = GROUP_RANGES.get(((prefs or {}).get("groupSize") or "").split(" ")[0])
    if size and size[0] <= event["capacity"] <= size[1]:
        score += 10
        reasons.append("Group size fits your preference")

    if event["spots_left"] > 0:
        score += 10
        reasons.append(f"{event['spots_left']} of {event['capacity']} places left")
    else:
        score -= 10
        reasons.append("Currently full; you can join the waitlist")
    return max(0, min(100, score)), reasons


def run(user_id: int, query: str = "", limit: int = 6) -> dict:
    query = query.strip()
    try:
        prefs = get_user_preferences(user_id)
        intent = parse_intent(query)
        used_llm = bool(query) and not (intent["city"] and intent["style"]) and _llm_fill(query, intent)

        city = intent["city"] or _profile_city(prefs)
        events = search_events(city or "", intent["style"] or "", intent["date_from"], intent["date_to"])
        events = filter_events(events, free_only=bool(intent["free"]), levels={intent["level"]} if intent["level"] else None)

        ranked = []
        for event in events:
            availability = check_event_availability(event["id"])
            if availability is None:
                continue
            event["spots_left"] = availability["spots_left"]
            score, reasons = _score(event, intent, prefs)
            ranked.append({"event": event, "score": score, "reasons": reasons})
        ranked.sort(key=lambda r: (-r["score"], r["event"]["date"], r["event"]["start_time"]))
        recommendations = ranked[:limit]

        if recommendations:
            message = f"Found {len(ranked)} upcoming walk{'s' if len(ranked) != 1 else ''}" + (f" in {city}" if city else "") + "."
        else:
            others = [c for c in cities_with_events() if c != city]
            message = (
                f"No upcoming walks match" + (f" in {city}" if city else "") + " right now."
                + (f" Walks are currently listed in: {', '.join(others)}." if others else "")
            )
        result = {
            "agent": AGENT_NAME,
            "message": message,
            "city": city,
            "intent": {k: (v.isoformat() if isinstance(v, date) else v) for k, v in intent.items()},
            "used_llm": used_llm,
            "recommendations": recommendations,
        }
        log_run(AGENT_NAME, "discover", query or "profile recommendations", f"{len(recommendations)} results in {city}", True, user_id)
        return result
    except Exception as exc:
        log_run(AGENT_NAME, "discover", query or "profile recommendations", f"error: {exc}", False, user_id)
        raise


class EventNotFound(Exception):
    pass


NO_INTENT = {"city": None, "style": None, "level": None, "free": None}


def _verdict(score: int) -> str:
    return "Great match" if score >= 75 else "Good match" if score >= 55 else "Fair match" if score >= 35 else "Low match"


def _considerations(event: dict, prefs: dict | None) -> list[str]:
    notes = []
    prefs = prefs or {}
    home = _profile_city(prefs)
    if home and home.lower() != event["city"].lower():
        notes.append(f"This walk is in {event['city']}, but your profile city is {home}.")
    if prefs.get("interests") and event["style"] not in prefs["interests"]:
        notes.append(f"{event['style']} isn't one of your listed interests, so it's a chance to try something new.")
    wanted = prefs.get("experience")
    if wanted in LEVEL_ORDER:
        gap = LEVEL_ORDER.index(event["level"]) - LEVEL_ORDER.index(wanted)
        if gap >= 2:
            notes.append(f"It's pitched at {event['level']} level and you're {wanted}, so expect a faster pace.")
        elif gap <= -2:
            notes.append(f"It's a {event['level']} walk, so it may feel basic for your {wanted} experience.")
    if event["fee"] > 0 and prefs.get("budget") == "Free events":
        notes.append(f"This is a paid walk (₹{event['fee']}), and you prefer free events.")
    if event["start_time"] < "07:00":
        notes.append(f"It's an early start at {event['start_time']}.")
    if event["spots_left"] == 0:
        notes.append("The walk is full, so you would join the waitlist.")
    return notes


def _summary(event: dict, score: int, strengths: list[str], notes: list[str]) -> tuple[str, str]:
    lower = lambda s: s[0].lower() + s[1:]  # noqa: E731
    verdict = _verdict(score)
    if score >= 55 or not notes:
        fallback = f"{verdict} for you. {strengths[0] if strengths else 'Worth a look'}." + (f" Worth knowing: {lower(notes[0])}" if notes else "")
    else:
        fallback = f"{verdict} for you. {notes[0]}" + (f" On the plus side: {lower(strengths[0])}." if strengths else "")
    text = llm.complete(MATCH, f"Walk: {event['title']} ({event['style']}, {event['level']}) in {event['city']}\n"
                               f"Strengths: {strengths}\nConsiderations: {notes}", timeout=4)  # the popup must stay snappy
    # The model may only rephrase; drop it if it invents numbers or rambles.
    if text and 20 <= len(text) <= 300 and not re.search(r"\d", text):
        return text, "ai"
    return fallback, "rules"


def evaluate(user_id: int, event_id: int) -> dict:
    """How well one walk fits this photographer, plus the host's guidelines, shown before they reserve."""
    try:
        event = get_event(event_id)
        if event is None:
            raise EventNotFound(str(event_id))
        prefs = get_user_preferences(user_id)
        score, strengths = _score(event, NO_INTENT, prefs)
        notes = _considerations(event, prefs)
        home = _profile_city(prefs)
        if home:  # discovery already filters by city; for a single walk the city is part of the fit
            if home.lower() == event["city"].lower():
                score = min(100, score + 15)
                strengths.insert(0, f"In {event['city']}, your home city")
            else:
                score = max(0, score - 15)
        summary, source = _summary(event, score, strengths, notes)
        result = {
            "agent": AGENT_NAME,
            "event_id": event_id,
            "score": score,
            "verdict": _verdict(score),
            "summary": summary,
            "summary_source": source,
            "strengths": strengths,
            "considerations": notes,
            "guidelines": host_guidelines(event),
        }
        log_run(AGENT_NAME, "match", f"event {event_id}", f"{score}/100 {result['verdict']}", True, user_id)
        return result
    except EventNotFound:
        log_run(AGENT_NAME, "match", f"event {event_id}", "event not found", False, user_id)
        raise
    except Exception as exc:
        log_run(AGENT_NAME, "match", f"event {event_id}", f"error: {exc}", False, user_id)
        raise

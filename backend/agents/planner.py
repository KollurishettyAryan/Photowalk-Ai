"""Event Planner Agent: turns a natural-language event idea into a structured draft.

Facts the organizer states are extracted with rules. Anything the agent fills in itself
(description, times, level, equipment) is labelled as a suggestion. Mandatory facts that were not stated,
including the meeting point, are reported as questions instead of being guessed.
The agent never saves or publishes: the organizer reviews and approves in the UI."""

import os
import re
from datetime import date, datetime, timedelta

from agents.discovery import CITY_ALIASES, LEVEL_WORDS, STYLE_WORDS
from agents.llm import complete
from agents.prompts import PHOTO_PICK
from agents.runlog import log_run
from agents.safety import review_draft
from agents.tools.photo_tools import analyse, city_counts, scan_pictures, shortlist, used_pictures
from agents.tools.photography_tools import CAMERA, KB, recommend_equipment, recommend_photography_themes, time_of_day

AGENT_NAME = "Event Planner"

WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
MONTH_RE = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"

_UNITS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
_UNIT_ORD = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth"]
_TEENS = ["ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TEEN_ORD = ["tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth"]
NUMBER_WORDS: dict[str, int] = {}
for _i, (_c, _o) in enumerate(zip(_UNITS, _UNIT_ORD), 1):
    NUMBER_WORDS[_c] = NUMBER_WORDS[_o] = _i
for _i, (_c, _o) in enumerate(zip(_TEENS, _TEEN_ORD), 10):
    NUMBER_WORDS[_c] = NUMBER_WORDS[_o] = _i
for _tens, _base, _ord in (("twenty", 20, "twentieth"), ("thirty", 30, "thirtieth")):
    NUMBER_WORDS[_tens] = NUMBER_WORDS[_ord] = _base
    for _i, (_c, _o) in enumerate(zip(_UNITS, _UNIT_ORD), 1):
        if _base + _i <= 31:
            for _sep in (" ", "-", ""):
                NUMBER_WORDS[f"{_tens}{_sep}{_c}"] = NUMBER_WORDS[f"{_tens}{_sep}{_o}"] = _base + _i
NUMBER_RE = "|".join(sorted(map(re.escape, NUMBER_WORDS), key=len, reverse=True))

MERIDIEM = r"(a\.?\s?m\.?|p\.?\s?m\.?)"
PERIOD_WORDS = {"morning": "am", "sunrise": "am", "dawn": "am", "afternoon": "pm", "evening": "pm", "sunset": "pm", "night": "pm"}
TITLE_WORDS = r"\b(walk|walks|photography|photo|photos|photowalk|shoot|trail|tour|crawl|meetup|session)\b"
TITLE_STOP = (r"\s+(?:in|at|near|around|on|for|from|with|this|next|tomorrow|today|tonight|date|dated|charging|costing|starting|"
              r"between|by|where|which|that)\b")

QUESTIONS = {
    "city": "Which city will the walk be in?",
    "style": "What photography style is it (Street, Nature, Night, Portrait, Architecture, Travel, Wildlife, Landscape)?",
    "location": "Where should people meet? Give the exact meeting point.",
    "date": "Which date should it be on?",
    "capacity": "How many people can join (2 to 20)?",
    "fee": "What is the fee per person? Say 'free' if there is none.",
}


def _find(words: dict[str, str], text: str) -> str | None:
    for word, value in words.items():
        if re.search(rf"\b{re.escape(word)}\b", text):
            return value
    return None


def _date_or_none(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _upcoming(month: int, day: int, today: date) -> date | None:
    found = _date_or_none(today.year, month, day)
    if found and found < today:
        found = _date_or_none(today.year + 1, month, day)
    return found


def _year(value: str | None) -> int | None:
    if not value:
        return None
    return int(value) + 2000 if len(value) == 2 else int(value)


def parse_date(text: str, today: date) -> date | None:
    """Understands 26-11-2026, 26/11/2026, 26.11.26, 2026-11-26, 26th November 2026, Nov 26, 2026,
    the twenty-sixth of November, 26/11, today, tomorrow, day after tomorrow, in 3 days and weekdays.
    Numeric dates are read day-first (Indian format) unless that is impossible."""
    t = re.sub(rf"\b({NUMBER_RE})\b(?=(?:\s+of)?\s+{MONTH_RE}\b)", lambda m: str(NUMBER_WORDS[m[1]]), text.lower())
    t = re.sub(rf"\b{MONTH_RE}\s+(?:the\s+)?({NUMBER_RE})\b", lambda m: f"{m[1]} {NUMBER_WORDS[m[2]]}", t)

    m = re.search(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", t)
    if m:
        return _date_or_none(int(m[1]), int(m[2]), int(m[3]))
    m = re.search(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})\b", t)
    if m:
        day, month = int(m[1]), int(m[2])
        if month > 12 >= day:
            day, month = month, day
        return _date_or_none(_year(m[3]), month, day)
    m = re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?(?:\s+of)?[\s-]+{MONTH_RE}(?:[\s,-]+(\d{{4}}))?\b", t)
    if not m:
        m2 = re.search(rf"\b{MONTH_RE}[\s-]+(?:the\s+)?(\d{{1,2}})(?:st|nd|rd|th)?\b(?!\s*(?:people|persons|members|spots|seats))(?:,?\s+(\d{{4}}))?", t)
        if m2:
            m = (m2[0], m2[2], m2[1], m2[3])
    if m:
        day, mon, year = int(m[1]), MONTHS[m[2][:3]], _year(m[3])
        return _date_or_none(year, mon, day) if year else _upcoming(mon, day, today)
    m = re.search(r"\b(\d{1,2})/(\d{1,2})\b(?!/)", t)
    if m:
        day, month = int(m[1]), int(m[2])
        if month > 12 >= day:
            day, month = month, day
        return _upcoming(month, day, today)

    if re.search(r"\bday after tomorrow\b", t):
        return today + timedelta(days=2)
    if re.search(r"\btomorrow\b", t):
        return today + timedelta(days=1)
    if re.search(r"\b(today|tonight)\b", t):
        return today
    m = re.search(rf"\bin\s+(\d{{1,2}}|{NUMBER_RE})\s+days?\b", t)
    if m:
        return today + timedelta(days=int(m[1]) if m[1].isdigit() else NUMBER_WORDS[m[1]])
    for name, idx in WEEKDAYS.items():
        if re.search(rf"\b{name}\b", t):
            ahead = (idx - today.weekday()) % 7
            return today + timedelta(days=ahead or 7)
    return None


def _minutes(hour: int, minute: int, meridiem: str | None) -> int | None:
    if minute > 59:
        return None
    if meridiem:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if meridiem == "pm" else 0)
    elif hour > 23:
        return None
    return hour * 60 + minute


def _mer(value: str | None) -> str | None:
    return None if not value else ("pm" if value.strip().startswith("p") else "am")


def _hhmm(total: int) -> str:
    return f"{total // 60:02d}:{total % 60:02d}"


def _duration(t: str) -> int | None:
    m = re.search(rf"\b(\d{{1,2}}(?:\.\d)?|an?|one|two|three|four|five|six)\s*(?:-\s*)?(?:and a half\s+)?(?:hours?|hrs?)\b", t)
    if m:
        words = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
        hours = float(m[1]) if m[1][0].isdigit() else words[m[1]]
        hours += 0.5 if "and a half" in m[0] else 0
        return int(hours * 60) if 0 < hours <= 12 else None
    m = re.search(r"\b(\d{2,3})\s*(?:minutes|mins?)\b", t)
    return int(m[1]) if m and 15 <= int(m[1]) <= 720 else None


def parse_times(text: str, style: str | None) -> dict:
    """Start and end time. Understands 6am to 8am, 6-8am, 6:30 to 8, 18:00-20:00, from 6 till 8 in the morning,
    until 9am, for 2 hours, and words such as sunrise or evening. Returns start, end and whether each was stated."""
    t = text.lower()
    period = next((v for w, v in PERIOD_WORDS.items() if re.search(rf"\b{w}\b", t)), None)
    start = end = None

    rng = re.compile(rf"(?<![\d:./-])(\d{{1,2}})(?:[:.](\d{{2}}))?\s*{MERIDIEM}?\s*(?:to|till|until|til|upto|up to|-|–|—|and)\s*"
                     rf"(\d{{1,2}})(?:[:.](\d{{2}}))?\s*{MERIDIEM}?(?![\w/-]|\.\d)")
    for m in rng.finditer(t):
        sm, em = _mer(m[3]), _mer(m[6])
        has_colon = bool(m[2] or m[5])
        if not (sm or em or has_colon or period):
            continue
        h1, m1, h2, m2 = int(m[1]), int(m[2] or 0), int(m[4]), int(m[5] or 0)
        if not (sm or em) and not (has_colon and max(h1, h2) > 12):
            sm = em = period if (h1 <= 12 and h2 <= 12) else None
        if em and not sm:
            sm = em
            if (_minutes(h1, m1, sm) or 0) >= (_minutes(h2, m2, em) or 0) and em == "pm":
                sm = "am"
        a, b = _minutes(h1, m1, sm), _minutes(h2, m2, em or sm)
        if a is None or b is None:
            continue
        if not em and b <= a and b + 720 < 1440:
            b += 720
        start, end = a, b
        break

    if start is None:
        single = re.compile(rf"(?:\b(till|until|to|ends?\s+(?:at|by)|finish(?:es|ing)?\s+(?:at|by)|upto|up to)\s+)?"
                            rf"(?<![\d:./-])(?:(\d{{1,2}})(?:[:.](\d{{2}}))?\s*{MERIDIEM}(?![\w])|(\d{{1,2}}):(\d{{2}})\b|\b(noon|midnight)\b)")
        for m in single.finditer(t):
            if m[7]:
                value = 720 if m[7] == "noon" else 0
            elif m[2]:
                value = _minutes(int(m[2]), int(m[3] or 0), _mer(m[4]))
            else:
                value = _minutes(int(m[5]), int(m[6]), None)
            if value is None:
                continue
            if m[1]:
                end = end if end is not None else value
            elif start is None:
                start = value

    start_stated = start is not None
    if start is None:
        for word, value in (("sunrise", "06:00"), ("morning", "07:00"), ("afternoon", "15:00"), ("sunset", "17:30"),
                            ("golden hour", "17:00"), ("evening", "17:30"), ("night", "19:30")):
            if word in t:
                start, start_stated = int(value[:2]) * 60 + int(value[3:]), True
                break
    if start is None:
        start = 19 * 60 + 30 if style == "Night" else 7 * 60

    end_stated = end is not None
    if end is None:
        span = _duration(t)
        end_stated = span is not None
        end = start + (span or 150)
    return {"start": _hhmm(start), "start_stated": start_stated, "end": _hhmm(min(end, 23 * 60 + 59)), "end_stated": end_stated}


def parse_fee(text: str) -> int | None:
    t = text.lower()
    m = re.search(r"(?:₹|rs\.?|inr)\s*(\d{1,5})\b", t) or re.search(r"\b(\d{1,5})\s*(?:rupees|rs|inr)\b", t) or re.search(r"\bfee\s*(?:of|is|:)?\s*(\d{1,5})\b", t)
    if m:
        return int(m[1])
    return 0 if re.search(r"\b(free|no charge|no fee)\b", t) else None


def parse_capacity(text: str) -> int | None:
    t = re.sub(rf"\b({NUMBER_RE})\b", lambda m: str(NUMBER_WORDS[m[1]]), text.lower())
    m = (re.search(r"\b(\d{1,3})\s*(?:people|persons|photographers|participants|seats|spots|members|attendees|places)\b", t)
         or re.search(r"\b(?:group of|max(?:imum)?(?: of)?|up to|limit(?:ed)? to|capacity(?: of| is|:)?)\s*(\d{1,3})\b", t)
         or re.search(r"\bfor\s+(\d{1,3})\b(?!\s*(?:hours?|hrs?|minutes|mins|am|pm|days?))", t))
    return int(m[1]) if m else None


def parse_location(text: str, city: str | None) -> str | None:
    """Only a place the organizer actually names; the agent never picks a meeting point itself."""
    m = re.search(r"\bmeeting\s+(?:point|area|spot|place|location)\s*(?:is|will be|:|-|at)?\s*([^.,;\n]{3,80})", text, re.I)
    place = m[1].strip() if m else None
    if not place:
        m = re.search(r"\b(?:at|near|around|meet(?:ing)? at|starting (?:at|from)|from)\s+((?:[A-Z][\w'’.-]*)(?:\s+(?:[A-Z][\w'’.-]*|of|and|the|near))*)", text)
        place = m[1].strip(" .") if m else None
    if not place or (city and place.lower() == city.lower()):
        return None
    return place


def parse_title(text: str) -> str | None:
    """The organizer's own name for the walk: an explicit title, a quoted name, or the walk phrase they open with
    ("A street style, morning walk photography in Hyderabad..." -> "Morning walk photography")."""
    m = (re.search(r"[\"“]?([^\"”.,\n]{3,80}?)[\"”]?\s+as\s+(?:the\s+|a\s+|its\s+)?(?:event\s+|walk\s+)?title\b", text, re.I)
         or re.search(r"\b(?:titled|title(?:\s+is)?|called|named|name\s+(?:it|is))\s*[:\-–]?\s*[\"“‘']?([^\"”’'\n.,]{3,80})", text, re.I)
         or re.search(r"[\"“‘]([^\"”’\n]{3,80})[\"”’]", text))
    if m:
        return m[1].strip()
    first = re.split(r"[.!?\n]", text.strip(), maxsplit=1)[0]
    first = re.sub(r"^\s*(?:(?:hi|hello|hey)\b[\s,!]*)?(?:(?:i|we)\s+(?:want|would like|'d like|plan|am planning|are planning)\s+to\s+"
                   r"(?:organi[sz]e|host|plan|run|do|conduct|arrange|have|create)\s+|let'?s\s+(?:do|organi[sz]e|host|plan|have|run)\s+|"
                   r"(?:organi[sz]e|host|plan|create)\s+)", "", first, flags=re.I)
    for part in first.split(","):
        if not re.search(TITLE_WORDS, part, re.I):
            continue
        phrase = re.split(TITLE_STOP, part, maxsplit=1, flags=re.I)[0]
        phrase = re.sub(r"^\s*(?:(?:a|an|the|one|our|my)\s+)?(?:(?:free|paid)\s+)?", "", phrase, flags=re.I).strip(" -:")
        if 2 <= len(phrase.split()) <= 8 and len(phrase) <= 80:
            return phrase[0].upper() + phrase[1:]
    return None


def plan(idea: str, today: date | None = None) -> dict:
    today = today or date.today()
    text = idea.strip()
    lower = text.lower()
    stated: dict = {}

    for key, val in (("city", _find(CITY_ALIASES, lower)), ("style", _find(STYLE_WORDS, lower)), ("level", _find(LEVEL_WORDS, lower)),
                     ("date", parse_date(text, today)), ("capacity", parse_capacity(text)), ("fee", parse_fee(text)),
                     ("title", parse_title(text))):
        if val is not None:
            stated[key] = val
    times = parse_times(text, stated.get("style"))
    start = times["start"]
    if times["start_stated"]:
        stated["start_time"] = start
    if times["end_stated"]:
        stated["end_time"] = times["end"]
    place = parse_location(text, stated.get("city"))
    if place:
        stated["location"] = place

    style, city = stated.get("style"), stated.get("city")
    level = stated.get("level") or "Beginner"
    suggested: dict = {}
    if "level" not in stated:
        suggested["level"] = level
    if "start_time" not in stated:
        suggested["start_time"] = start
    if "end_time" not in stated:
        suggested["end_time"] = times["end"]

    when = time_of_day(start)
    if style in KB:
        themes = recommend_photography_themes(style, level)
        gear = recommend_equipment(style, CAMERA, when, "")[:3]
        suggested["equipment"] = "; ".join(gear)
        place_name = stated.get("location") or city or "the city"
        theme_line = f" We'll explore themes such as {themes[0].lower()}" + (f" and {themes[1].lower()}" if len(themes) > 1 else "") + "." if themes else ""
        if "title" not in stated:
            suggested["title"] = f"{city + ' ' if city else ''}{style} Photography Walk"
        suggested["description"] = (
            f"Join a relaxed {style.lower()} photography walk around {place_name}, pitched at {level.lower()} level.{theme_line} "
            f"We'll share tips along the way and finish with a short group review of our favourite frames."
        )

    draft = {"title": "", "description": "", "city": "", "location": "", "date": None, "start_time": "", "end_time": "",
             "style": "", "level": "", "capacity": None, "fee": None, "equipment": ""}
    draft.update(suggested)
    draft.update({k: (v.isoformat() if isinstance(v, date) else v) for k, v in stated.items()})

    missing = [{"field": f, "question": QUESTIONS[f]} for f in ("city", "style", "location", "date", "capacity", "fee") if f not in stated]
    return {"draft": draft, "stated": sorted(stated), "suggested": sorted(set(suggested) - set(stated)), "missing": missing}


def run(idea: str, user_id: int | None = None) -> dict:
    try:
        result = plan(idea)
        safety = review_draft(result["draft"])
        result["safety"] = {"agent": "Trust & Safety Agent", **{k: safety[k] for k in ("verdict", "flags", "can_publish")}}
        result["agent"] = AGENT_NAME
        result["notice"] = "This is a draft only. Nothing is saved or published until you review it and approve."
        log_run(AGENT_NAME, "plan", idea[:200], f"{len(result['missing'])} missing / safety {safety['verdict']}", True, user_id)
        return result
    except Exception as exc:
        log_run(AGENT_NAME, "plan", idea[:200], f"error: {exc}", False, user_id)
        raise


def _llm_pick(title: str, location: str, description: str, analysis: dict, candidates: list[dict]) -> tuple[int, str, str]:
    """The LLM chooses from the rule-based shortlist. Returns (index into candidates, chosen_by, note)."""
    if len(candidates) == 1:
        return 0, "rules", "Only one unused photo matched, so it was chosen directly."
    order = sorted(range(len(candidates)), key=lambda i: candidates[i]["label"])  # neutral order, not the rule ranking
    listing = "\n".join(
        f"{n}. {candidates[i]['label']}" + (f" ({', '.join(candidates[i]['themes'])})" if candidates[i]["themes"] else "")
        for n, i in enumerate(order, 1)
    )
    prompt = (f"Walk: {title}. Area: {location}. Category: {analysis['style']}. City: {analysis['city']}.\n"
              f"Description: {description[:300]}\nPhotos:\n{listing}\nWhich photo number best shows this walk?")
    reply = complete(PHOTO_PICK, prompt, timeout=float(os.getenv("PHOTO_LLM_TIMEOUT", "20")), max_tokens=16) or ""
    found = re.fullmatch(r"\s*(\d{1,2})\W*", reply) or re.search(r"(?:answer|number|photo|is)\W{0,3}(?:is\W{0,3})?(\d{1,2})\b", reply, re.I)
    if not found or not 1 <= int(found.group(1)) <= len(order):
        return 0, "rules", "The LLM didn't give a usable answer, so the best rule-based match is shown first."
    pick = order[int(found.group(1)) - 1]
    if any(c["place_match"] for c in candidates) and not candidates[pick]["place_match"]:
        return 0, "rules", "The LLM chose a photo of a different place, so the photo of your walk's location is shown first."
    return pick, "llm", ""


def suggest_photos(title: str, location: str, description: str, city: str, style: str, user_id: int | None = None) -> dict:
    """Read what the walk is about, shortlist unused photos from the Pictures folder and let the LLM choose."""
    summary = f"{title} / {city} / {style}"[:200]
    try:
        pictures = scan_pictures()
        used = used_pictures(pictures)
        analysis = analyse(title, location, description, city, style, pictures)
        candidates = shortlist(analysis, pictures, used)
        chosen_by, note = "rules", ""
        if candidates:
            pick, chosen_by, note = _llm_pick(title, location, description, analysis, candidates)
            candidates.insert(0, candidates.pop(pick))
        available, total = city_counts(city, pictures, used)
        if not candidates:
            note = (f"All {total} photos in Pictures/{city.strip()} are already used on the site. Add more photos to that folder or upload your own."
                    if total else f"There is no Pictures/{city.strip()} folder yet. Add photos there or upload your own.")
        suggestions = [{k: c[k] for k in ("url", "label", "score", "reasons")} for c in candidates[:3]]
        log_run(AGENT_NAME, "pick_photo", summary, f"{suggestions[0]['label']} via {chosen_by}" if suggestions else "none available", True, user_id)
        return {"agent": AGENT_NAME, "analysis": analysis, "suggestions": suggestions, "chosen_by": chosen_by, "note": note,
                "available": available, "total": total}
    except Exception as exc:
        log_run(AGENT_NAME, "pick_photo", summary, f"error: {exc}", False, user_id)
        raise

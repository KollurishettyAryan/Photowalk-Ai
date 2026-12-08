"""Photography Expert Agent: camera-, style- and event-aware advice.

Structured advice always comes from the vetted knowledge base. The LLM may only rephrase it
for a specific question, and its text is discarded if it contradicts the user's camera."""

import re

from agents import llm
from agents.discovery import STYLE_WORDS
from agents.prompts import PHOTOGRAPHY
from agents.runlog import log_run
from agents.tools.discovery_tools import get_event
from agents.tools.photography_tools import (
    KB,
    PHONE,
    daily_challenge,
    generate_shooting_tips,
    get_camera_profile,
    recommend_equipment,
    recommend_photography_themes,
    time_of_day,
)

AGENT_NAME = "Photography Expert"
NON_PHONE_TERMS = re.compile(r"\b(dslr|mirrorless|interchangeable|tripod head|prime lens)\b", re.I)
ECHO = re.compile(r"\b(the camera is|the style is|the experience is|the time is|the tips are)\b", re.I)


class EventNotFound(Exception):
    pass


def _focus(question: str) -> str:
    text = question.lower()
    if re.search(r"\b(carry|bring|pack|gear|equipment|lens|lenses|kit)\b", text):
        return "equipment"
    if re.search(r"\b(setting|settings|iso|aperture|shutter|exposure|mode)\b", text):
        return "settings"
    return "tips"


def _deterministic_answer(focus: str, style: str, camera: dict, equipment: list[str], tips: list[str], settings: str) -> str:
    who = f"your {camera['camera_type'].lower()}" if camera["known"] else "your camera"
    if focus == "equipment":
        return f"For {style.lower()} photography with {who}, bring: " + "; ".join(equipment) + "."
    if focus == "settings":
        return f"Suggested settings for {style.lower()} with {who}: {settings}"
    return f"Top tips for {style.lower()} with {who}: " + " ".join(tips[:3])


def _llm_answer(question: str, facts: dict, camera_class: str) -> str | None:
    text = llm.complete(PHOTOGRAPHY, f"Facts: {facts}\nQuestion: {question}")
    if not text or len(text) < 20:
        return None
    if camera_class == PHONE and NON_PHONE_TERMS.search(text):
        return None
    if ECHO.search(text):  # the small model sometimes just restates the facts it was given
        return None
    return text


def run(user_id: int, event_id: int | None = None, question: str = "") -> dict:
    question = question.strip()
    try:
        camera = get_camera_profile(user_id)
        event = None
        if event_id is not None:
            event = get_event(event_id)
            if event is None:
                raise EventNotFound(str(event_id))

        asked_style = next((v for k, v in STYLE_WORDS.items() if re.search(rf"\b{k}\b", question.lower())), None)
        style = (event["style"] if event else None) or asked_style or (camera["interests"][0] if camera["interests"] else "Street")
        when = time_of_day(event["start_time"]) if event else ("night" if re.search(r"\b(night|dark)\b", question.lower()) else "daylight")
        if event is None and when == "night" and not asked_style:
            style = "Night"

        if style not in KB:
            style = "Street"
        cam_class = camera["camera_class"]
        equipment = recommend_equipment(style, cam_class, when, camera["lens_details"])
        advice = generate_shooting_tips(style, cam_class, when, camera["experience"])
        themes = recommend_photography_themes(style, camera["experience"])
        challenge = daily_challenge(style)

        answer = None
        answer_source = None
        if question:
            focus = _focus(question)
            answer = _deterministic_answer(focus, style, camera, equipment, advice["tips"], advice["settings"])
            answer_source = "rules"
            facts = {"camera": camera["camera_type"], "experience": camera["experience"], "style": style,
                     "time": when, "equipment": equipment[:4], "tips": advice["tips"][:3], "settings": advice["settings"]}
            ai = None if focus in ("equipment", "settings") else _llm_answer(question, facts, cam_class)
            if ai:
                answer, answer_source = ai, "ai"

        result = {
            "agent": AGENT_NAME,
            "style": style,
            "time_of_day": when,
            "camera": {k: camera[k] for k in ("camera_type", "model", "experience", "known")},
            "event": {"id": event["id"], "title": event["title"]} if event else None,
            "equipment": equipment,
            "tips": advice["tips"],
            "settings": advice["settings"],
            "themes": themes,
            "challenge": challenge,
            "answer": answer,
            "answer_source": answer_source,
        }
        log_run(AGENT_NAME, "advise", question or f"advice for {style}", f"{style} / {camera['camera_type']} / {when} / {answer_source or 'no question'}", True, user_id)
        return result
    except EventNotFound:
        log_run(AGENT_NAME, "advise", question or "event advice", f"event {event_id} not found", False, user_id)
        raise
    except Exception as exc:
        log_run(AGENT_NAME, "advise", question or "advice", f"error: {exc}", False, user_id)
        raise

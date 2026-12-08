"""Master Orchestrator: a LangGraph that understands a request, routes it to the right
specialist agents through shared state, and composes one clear reply.

Routing is rule-based and deterministic. Specialists run in graph nodes, each node records a
step in the shared state, and any failure is reported honestly instead of being hidden.
The orchestrator only books after the user explicitly confirms an offer it made; until then
registration is only *checked*."""

import operator
import re
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from agents import concierge, discovery, photography, planner, registration
from agents.runlog import log_run
from agents.tools.discovery_tools import get_event, get_user_preferences
from agents.tools.registration_tools import RegistrationError
from database.local_store import connect

AGENT_NAME = "Master Orchestrator"

PLAN_WORDS = re.compile(r"\b(organi[sz]e|host|create|plan|arrange|set up|start)\b.*\b(walk|event|meetup)\b|\bi want to (organi[sz]e|host)\b", re.I)
REGISTER_WORDS = re.compile(r"\b(book|register|reserve|sign me up|join|enrol+|rsvp|waitlist|cancel)\b", re.I)
STRONG_BOOK = re.compile(r"\b(book|reserve|sign me up|register|rsvp|enrol+)\b", re.I)
FIND_WORDS = re.compile(r"\b(find|search|recommend|looking for|near me|any (walks?|events?)|upcoming)\b", re.I)
DISCOVER_WORDS = re.compile(r"\b(find|search|show|recommend|suggest|looking for|any|upcoming|available|near me|walks?|events?)\b", re.I)
PHOTO_WORDS = re.compile(
    r"\b(tips?|settings?|camera|lens|lenses|gear|equipment|bring|carry|pack|how (do|to|can)|exposure|iso|aperture|shutter|"
    r"focus|compos\w+|shoot|photograph\w*|phone|smartphone|dslr|mirrorless|night|golden hour|challenge)\b",
    re.I,
)


class State(TypedDict, total=False):
    user_id: int
    message: str
    event_id: int | None
    event_named: bool
    profile: dict | None
    intent: str
    data: dict
    steps: Annotated[list, operator.add]
    errors: Annotated[list, operator.add]
    reply: str


def classify_intent(message: str, event_id: int | None, named: bool = False) -> str:
    text = message.strip()
    if PLAN_WORDS.search(text):
        return "plan_event"
    if event_id and STRONG_BOOK.search(text):
        return "register"
    if event_id and concierge.is_event_question(text) and (named or not FIND_WORDS.search(text)):
        return "event_qa"
    if REGISTER_WORDS.search(text) and not re.search(r"\b(find|search|show)\b", text, re.I):
        return "register"
    photo = bool(PHOTO_WORDS.search(text))
    find = bool(re.search(r"\b(find|search|show|recommend|looking for|upcoming|available|near me)\b", text, re.I))
    if find and (named or not (event_id and photo)):
        return "discover"
    if photo or event_id:
        return "photography"
    if DISCOVER_WORDS.search(text):
        return "discover"
    return "clarify"


def _step(agent: str, ok: bool, note: str) -> dict:
    return {"agent": agent, "status": "ok" if ok else "error", "note": note}


def load_profile(state: State) -> dict:
    try:
        prefs = get_user_preferences(state["user_id"])
        return {"profile": prefs, "steps": [_step("Orchestrator", True, "Loaded your profile" if prefs else "No profile saved yet")]}
    except Exception as exc:
        return {"profile": None, "errors": [f"profile: {exc}"], "steps": [_step("Orchestrator", False, "Could not load profile")]}


def classify(state: State) -> dict:
    intent = classify_intent(state["message"], state.get("event_id"), state.get("event_named", False))
    return {"intent": intent, "steps": [_step("Orchestrator", True, f"Understood request as: {intent.replace('_', ' ')}")]}


def route(state: State) -> str:
    return state["intent"]


def discovery_node(state: State) -> dict:
    try:
        result = discovery.run(state["user_id"], state["message"])
        count = len(result["recommendations"])
        return {"data": {"discovery": result}, "steps": [_step(discovery.AGENT_NAME, True, f"{count} matching walk{'s' if count != 1 else ''}")]}
    except Exception as exc:
        return {"errors": [f"discovery: {exc}"], "steps": [_step(discovery.AGENT_NAME, False, "Search failed")]}


def evaluate_node(state: State) -> dict:
    """Photography Expert judges how suitable the top match is for this user's camera."""
    recs = (state.get("data", {}).get("discovery") or {}).get("recommendations") or []
    if not recs:
        return {}
    top = recs[0]["event"]
    try:
        advice = photography.run(state["user_id"], top["id"])
        return {
            "data": {**state.get("data", {}), "suitability": {"event_id": top["id"], "title": top["title"], "advice": advice}},
            "steps": [_step(photography.AGENT_NAME, True, f"Checked fit of \u201c{top['title']}\u201d for your camera")],
        }
    except Exception as exc:
        return {"errors": [f"photography: {exc}"], "steps": [_step(photography.AGENT_NAME, False, "Could not evaluate suitability")]}


def photography_node(state: State) -> dict:
    try:
        advice = photography.run(state["user_id"], state.get("event_id"), state["message"])
        return {"data": {"photography": advice}, "steps": [_step(photography.AGENT_NAME, True, "Prepared camera-aware advice")]}
    except photography.EventNotFound:
        return {"errors": ["That event was not found."], "steps": [_step(photography.AGENT_NAME, False, "Event not found")]}
    except Exception as exc:
        return {"errors": [f"photography: {exc}"], "steps": [_step(photography.AGENT_NAME, False, "Advice unavailable")]}


def plan_node(state: State) -> dict:
    try:
        result = planner.run(state["message"], state["user_id"])
        flags = len(result["safety"]["flags"])
        return {
            "data": {"plan": result},
            "steps": [
                _step(planner.AGENT_NAME, True, "Drafted the event"),
                _step("Trust & Safety Agent", True, f"Reviewed the draft ({result['safety']['verdict']}, {flags} flag{'s' if flags != 1 else ''})"),
            ],
        }
    except Exception as exc:
        return {"errors": [f"planner: {exc}"], "steps": [_step(planner.AGENT_NAME, False, "Could not draft the event")]}


def register_node(state: State) -> dict:
    event_id = state.get("event_id")
    if not event_id:
        # No walk chosen yet: find candidates so the user can pick one to book.
        try:
            result = discovery.run(state["user_id"], state["message"])
            return {"data": {"registration": None, "discovery": result}, "steps": [_step(discovery.AGENT_NAME, True, "Looked for walks to book")]}
        except Exception as exc:
            return {"errors": [f"discovery: {exc}"], "data": {"registration": None}, "steps": [_step(discovery.AGENT_NAME, False, "Search failed")]}
    try:
        check = registration.check(state["user_id"], event_id)
        return {"data": {"registration": check}, "steps": [_step(registration.AGENT_NAME, True, "Checked availability (nothing booked)")]}
    except RegistrationError as exc:
        return {"errors": [exc.detail], "steps": [_step(registration.AGENT_NAME, False, exc.detail)]}
    except Exception as exc:
        return {"errors": [f"registration: {exc}"], "steps": [_step(registration.AGENT_NAME, False, "Check failed")]}


def event_qa_node(state: State) -> dict:
    event = get_event(state["event_id"])
    if event is None:
        return {"errors": ["That event was not found."], "steps": [_step(discovery.AGENT_NAME, False, "Event not found")]}
    answer = concierge.answer_event_question(event, state["message"], state.get("profile"))
    return {"data": {"event_qa": {"event": event, "answer": answer}}, "steps": [_step(discovery.AGENT_NAME, True, f"Answered from the details of \u201c{event['title']}\u201d")]}


def _booking_offer(user_id: int, event_id: int, check: dict | None = None) -> tuple[str, int, int | None]:
    """Reply that lays out the walk and asks for confirmation. Returns (reply, focus id, pending booking id)."""
    check = check or registration.check(user_id, event_id)
    event = get_event(event_id)
    if event is None:
        return check["reason"] or "I couldn't find that walk.", event_id, None
    has_phone = bool(concierge.user_profile_row(user_id)["phone"])
    return concierge.booking_offer(event, check, has_phone), event_id, (event_id if check["can_register"] else None)


def compose(state: State) -> dict:
    intent, data, errors = state["intent"], state.get("data", {}), state.get("errors", [])
    reply = ""
    focus: int | None = None
    pending: int | None = None

    if intent == "discover":
        found = data.get("discovery")
        if not found:
            reply = "I couldn't search for walks just now. Please try again in a moment."
        else:
            reply = concierge.discovery_reply(found, want_book=False)
            if found["recommendations"]:
                focus = found["recommendations"][0]["event"]["id"]
    elif intent == "event_qa":
        qa = data.get("event_qa")
        reply = qa["answer"] if qa else (errors[0] if errors else "I couldn't look that up just now. Please try again.")
        focus = qa["event"]["id"] if qa else None
    elif intent == "photography":
        adv = data.get("photography")
        if not adv:
            reply = errors[0] if errors else "I couldn't prepare advice just now. Please try again."
        else:
            reply = adv["answer"] or (f"For {adv['style'].lower()} with your {adv['camera']['camera_type'].lower()}: " + " ".join(adv["tips"][:2]))
            focus = state.get("event_id")
    elif intent == "plan_event":
        plan = data.get("plan")
        if not plan:
            reply = "I couldn't draft that event just now. Please try again."
        else:
            reply = "I've drafted your event, but nothing is saved or published until you approve it on the Create Event page."
            if plan["missing"]:
                reply += " I still need: " + "; ".join(m["question"] for m in plan["missing"])
            if plan["safety"]["flags"]:
                reply += " Trust & Safety flagged: " + "; ".join(f["message"] for f in plan["safety"]["flags"])
    elif intent == "register":
        check = data.get("registration")
        found = data.get("discovery")
        if check is None and found:
            recs = found["recommendations"]
            reply = concierge.discovery_reply(found, want_book=True)
            if len(recs) == 1:
                try:
                    reply, focus, pending = _booking_offer(state["user_id"], recs[0]["event"]["id"])
                except RegistrationError:
                    focus = recs[0]["event"]["id"]
            elif recs:
                focus = recs[0]["event"]["id"]
        elif check is None:
            reply = errors[0] if errors else "Which walk would you like? Tell me its name, or ask me to find one in your city."
        else:
            reply, focus, pending = _booking_offer(state["user_id"], check["event_id"], check)
    else:
        reply = concierge.smalltalk(state["message"], concierge.user_profile_row(state["user_id"])["name"]) or concierge.clarify_reply()

    if intent in ("discover", "event_qa", "register") and not errors:
        reply = concierge.polish(reply, state["message"])
    data = {**data, "focus_event_id": focus, "pending_event_id": pending}
    return {"reply": reply, "data": data, "steps": [_step("Orchestrator", True, "Combined the results")]}


def build_graph():
    graph = StateGraph(State)
    graph.add_node("load_profile", load_profile)
    graph.add_node("classify", classify)
    graph.add_node("discovery", discovery_node)
    graph.add_node("evaluate", evaluate_node)
    graph.add_node("photography", photography_node)
    graph.add_node("plan_event", plan_node)
    graph.add_node("register", register_node)
    graph.add_node("event_qa", event_qa_node)
    graph.add_node("compose", compose)

    graph.add_edge(START, "load_profile")
    graph.add_edge("load_profile", "classify")
    graph.add_conditional_edges(
        "classify", route,
        {"discover": "discovery", "photography": "photography", "plan_event": "plan_event", "register": "register", "event_qa": "event_qa", "clarify": "compose"},
    )
    graph.add_edge("discovery", "evaluate")
    graph.add_edge("evaluate", "compose")
    for node in ("photography", "plan_event", "register", "event_qa"):
        graph.add_edge(node, "compose")
    graph.add_edge("compose", END)
    return graph.compile()


_GRAPH = None


def _confirm_booking(user_id: int, message: str, pending_event_id: int) -> dict | None:
    """Handles the user's answer to \u201cshall I book it?\u201d. Returns None if the message isn't an answer to that."""
    base = {"agent": AGENT_NAME, "intent": "register", "errors": []}
    declined = concierge.NEGATIVE.match(message) is not None
    phone = concierge.parse_phone(message)
    if declined:
        reply = concierge.decline_reply()
        return {**base, "reply": reply, "steps": [_step("Orchestrator", True, "Booking declined")],
                "data": {"focus_event_id": pending_event_id, "pending_event_id": None}}
    if not (concierge.AFFIRM.match(message) or phone):
        return None

    steps = [_step("Orchestrator", True, "Understood your confirmation")]
    if phone:
        with connect() as conn:
            conn.execute("UPDATE users SET phone = ? WHERE id = ?", (phone, user_id))
    elif not concierge.user_profile_row(user_id)["phone"]:
        return {**base, "reply": "Happy to. What phone number can the host reach you on? Just type it here and I'll finish the booking.",
                "steps": steps, "data": {"focus_event_id": pending_event_id, "pending_event_id": pending_event_id}}
    try:
        booking = registration.register(user_id, pending_event_id)
    except RegistrationError as exc:
        return {**base, "errors": [exc.detail], "reply": f"I couldn't book that: {exc.detail}.",
                "steps": steps + [_step(registration.AGENT_NAME, False, exc.detail)],
                "data": {"focus_event_id": pending_event_id, "pending_event_id": None}}
    event = booking["event"]
    when = f"{concierge.fmt_date(event['date'])} at {concierge.fmt_time(event['start_time'])}"
    tail = "You'll find it under My bookings." if booking["status"] == "confirmed" else "I'll let you know here and in My bookings if a place opens up."
    return {**base, "reply": f"{booking['message']} See you at {event['location']} on {when}. {tail}",
            "steps": steps + [_step(registration.AGENT_NAME, True, f"Booking {booking['status']}")],
            "data": {"focus_event_id": pending_event_id, "pending_event_id": None, "booking": {"id": booking["id"], "status": booking["status"]}}}


def run(user_id: int, message: str, event_id: int | None = None, pending_event_id: int | None = None) -> dict:
    global _GRAPH
    message = message.strip()
    try:
        if pending_event_id:
            handled = _confirm_booking(user_id, message, pending_event_id)
            if handled:
                log_run(AGENT_NAME, "register", message[:200], f"{len(handled['steps'])} steps, {len(handled['errors'])} errors", not handled["errors"], user_id)
                return handled
        if _GRAPH is None:
            _GRAPH = build_graph()
        named = concierge.find_event_in_text(message)
        final = _GRAPH.invoke({
            "user_id": user_id, "message": message, "event_id": named or event_id, "event_named": bool(named),
            "data": {}, "steps": [], "errors": [],
        })
        result = {
            "agent": AGENT_NAME,
            "intent": final["intent"],
            "reply": final["reply"],
            "steps": final["steps"],
            "errors": final.get("errors", []),
            "data": final.get("data", {}),
        }
        log_run(AGENT_NAME, final["intent"], message[:200], f"{len(final['steps'])} steps, {len(result['errors'])} errors", not result["errors"], user_id)
        return result
    except Exception as exc:
        log_run(AGENT_NAME, "orchestrate", message[:200], f"error: {exc}", False, user_id)
        raise

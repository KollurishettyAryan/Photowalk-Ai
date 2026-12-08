from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agents import discovery, orchestrator, photography, planner, safety
from routes.auth import current_user
from schemas.auth import UserOut

router = APIRouter(prefix="/agents", tags=["agents"])


class DiscoverRequest(BaseModel):
    query: str = Field(default="", max_length=300)


class AdviceRequest(BaseModel):
    event_id: int | None = None
    question: str = Field(default="", max_length=300)


class AskRequest(BaseModel):
    message: str = Field(min_length=2, max_length=500)
    event_id: int | None = None
    pending_event_id: int | None = None


class MatchRequest(BaseModel):
    event_id: int


class PhotoRequest(BaseModel):
    title: str = Field(default="", max_length=120)
    location: str = Field(default="", max_length=160)
    description: str = Field(default="", max_length=2000)
    city: str = Field(default="", max_length=60)
    style: str = Field(default="", max_length=30)


@router.post("/suggest-photo")
def suggest_photo(body: PhotoRequest, user: UserOut = Depends(current_user)) -> dict:
    try:
        return planner.suggest_photos(body.title, body.location, body.description, body.city, body.style, user.id)
    except Exception:
        raise HTTPException(status_code=503, detail="Photo suggestions are unavailable right now. Please try again.")


@router.post("/event-match")
def event_match(body: MatchRequest, user: UserOut = Depends(current_user)) -> dict:
    try:
        return discovery.evaluate(user.id, body.event_id)
    except discovery.EventNotFound:
        raise HTTPException(status_code=404, detail="Event not found")
    except Exception:
        raise HTTPException(status_code=503, detail="The match check is unavailable right now. Please try again.")


@router.post("/ask")
def ask(body: AskRequest, user: UserOut = Depends(current_user)) -> dict:
    try:
        return orchestrator.run(user.id, body.message, body.event_id, body.pending_event_id)
    except Exception:
        raise HTTPException(status_code=503, detail="The assistant is unavailable right now. Please try again.")


class PlanRequest(BaseModel):
    idea: str = Field(min_length=10, max_length=600)


class SafetyRequest(BaseModel):
    draft: dict


@router.post("/plan-event")
def plan_event(body: PlanRequest, user: UserOut = Depends(current_user)) -> dict:
    try:
        return planner.run(body.idea, user.id)
    except Exception:
        raise HTTPException(status_code=503, detail="The event planner is unavailable right now. Please try again.")


@router.post("/safety-check")
def safety_check(body: SafetyRequest, user: UserOut = Depends(current_user)) -> dict:
    try:
        return safety.run(body.draft, user.id)
    except Exception:
        raise HTTPException(status_code=503, detail="The safety check is unavailable right now. Please try again.")


@router.post("/photography-advice")
def photography_advice(body: AdviceRequest, user: UserOut = Depends(current_user)) -> dict:
    try:
        return photography.run(user.id, body.event_id, body.question)
    except photography.EventNotFound:
        raise HTTPException(status_code=404, detail="Event not found")
    except Exception:
        raise HTTPException(status_code=503, detail="The photography expert is unavailable right now. Please try again.")


@router.post("/discover")
def discover(body: DiscoverRequest, user: UserOut = Depends(current_user)) -> dict:
    try:
        return discovery.run(user.id, body.query)
    except Exception:
        raise HTTPException(status_code=503, detail="The discovery agent is unavailable right now. Please try again.")

from fastapi import APIRouter, Body, Depends, HTTPException

from agents import registration
from agents.tools.registration_tools import RegistrationError, list_bookings as fetch_bookings
from database.local_store import connect
from routes.auth import current_user
from schemas.auth import PhoneIn, UserOut

router = APIRouter(tags=["bookings"])


@router.post("/events/{event_id}/register", status_code=201)
def register(event_id: int, body: PhoneIn | None = Body(default=None), user: UserOut = Depends(current_user)) -> dict:
    # Hosts get each guest's phone number, so a booking needs one; it is saved for next time.
    if body is not None:
        with connect() as conn:
            conn.execute("UPDATE users SET phone = ? WHERE id = ?", (body.phone, user.id))
    elif not user.phone:
        with connect() as conn:
            live = conn.execute("SELECT 1 FROM events WHERE id = ? AND event_status = 'published'", (event_id,)).fetchone()
        if live:
            raise HTTPException(status_code=422, detail="Add your phone number so the host can reach you on the day")
    try:
        return registration.register(user.id, event_id)
    except RegistrationError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail)


@router.get("/events/{event_id}/registration-check")
def registration_check(event_id: int, user: UserOut = Depends(current_user)) -> dict:
    try:
        return registration.check(user.id, event_id)
    except RegistrationError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail)


@router.get("/bookings")
def list_bookings(user: UserOut = Depends(current_user)) -> dict:
    return {"bookings": fetch_bookings(user.id)}


@router.post("/bookings/{booking_id}/cancel")
def cancel(booking_id: int, user: UserOut = Depends(current_user)) -> dict:
    try:
        return registration.cancel(user.id, booking_id)
    except RegistrationError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail)

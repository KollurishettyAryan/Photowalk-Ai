import json
import sqlite3

from fastapi import APIRouter, Depends, Header, HTTPException, status

from database.local_store import connect
from schemas.auth import (
    AuthResponse,
    LoginRequest,
    PhoneIn,
    PreferencesIn,
    PreferencesOut,
    SignupRequest,
    UserOut,
)
from security import create_token, hash_password, read_token, verify_password

router = APIRouter()


def _onboarding_done(conn: sqlite3.Connection, user_id: int) -> bool:
    row = conn.execute(
        "SELECT onboarding_completed FROM user_preferences WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    return bool(row and row["onboarding_completed"])


def _user_from_token(authorization: str | None) -> UserOut | None:
    token = (authorization or "").removeprefix("Bearer ").strip()
    user_id = read_token(token) if token else None
    if user_id is None:
        return None
    with connect() as conn:
        row = conn.execute(
            "SELECT id, name, email, role, phone FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    return UserOut(**dict(row)) if row else None


def current_user(authorization: str | None = Header(default=None)) -> UserOut:
    user = _user_from_token(authorization)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please log in again")
    return user


def optional_user(authorization: str | None = Header(default=None)) -> UserOut | None:
    """For public endpoints that show more to some signed-in users (e.g. the host)."""
    return _user_from_token(authorization)


def admin_user(user: UserOut = Depends(current_user)) -> UserOut:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the admin can do this")
    return user


@router.post("/auth/signup", response_model=AuthResponse, status_code=201)
def signup(body: SignupRequest) -> AuthResponse:
    with connect() as conn:
        try:
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (body.name, body.email, hash_password(body.password)),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "An account with this email already exists"
            )
        user_id = cursor.lastrowid
    return AuthResponse(
        token=create_token(user_id),
        user=UserOut(id=user_id, name=body.name, email=body.email),
        onboarding_completed=False,
    )


@router.post("/auth/login", response_model=AuthResponse)
def login(body: LoginRequest) -> AuthResponse:
    with connect() as conn:
        row = conn.execute(
            "SELECT id, name, email, role, phone, password_hash FROM users WHERE email = ?",
            (body.email.strip().lower(),),
        ).fetchone()
        if row is None or not verify_password(body.password, row["password_hash"]):
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED, "Incorrect email or password"
            )
        done = _onboarding_done(conn, row["id"])
    return AuthResponse(
        token=create_token(row["id"]),
        user=UserOut(id=row["id"], name=row["name"], email=row["email"], role=row["role"], phone=row["phone"]),
        onboarding_completed=done,
    )


@router.get("/auth/me")
def me(user: UserOut = Depends(current_user)) -> dict:
    with connect() as conn:
        done = _onboarding_done(conn, user.id)
    return {"user": user, "onboarding_completed": done}


@router.put("/profile/phone")
def set_phone(body: PhoneIn, user: UserOut = Depends(current_user)) -> dict:
    with connect() as conn:
        conn.execute("UPDATE users SET phone = ? WHERE id = ?", (body.phone, user.id))
    return {"phone": body.phone}


@router.get("/profile/preferences", response_model=PreferencesOut)
def get_preferences(user: UserOut = Depends(current_user)) -> PreferencesOut:
    with connect() as conn:
        row = conn.execute(
            "SELECT preferences, onboarding_completed FROM user_preferences WHERE user_id = ?",
            (user.id,),
        ).fetchone()
    if row is None:
        return PreferencesOut(preferences=None, onboarding_completed=False)
    return PreferencesOut(
        preferences=PreferencesIn(**json.loads(row["preferences"])),
        onboarding_completed=bool(row["onboarding_completed"]),
    )


@router.put("/profile/preferences", response_model=PreferencesOut)
def save_preferences(
    body: PreferencesIn, user: UserOut = Depends(current_user)
) -> PreferencesOut:
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO user_preferences (user_id, preferences, onboarding_completed)
            VALUES (?, ?, 1)
            ON CONFLICT(user_id) DO UPDATE SET
                preferences = excluded.preferences,
                onboarding_completed = 1,
                updated_at = CURRENT_TIMESTAMP
            """,
            (user.id, body.model_dump_json()),
        )
    return PreferencesOut(preferences=body, onboarding_completed=True)

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class SignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_PATTERN.match(value):
            raise ValueError("Enter a valid email address")
        return value

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return value.strip()


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: Literal["member", "admin"] = "member"
    phone: str | None = None


class PhoneIn(BaseModel):
    phone: str = Field(max_length=25)

    @field_validator("phone")
    @classmethod
    def valid_phone(cls, value: str) -> str:
        cleaned = re.sub(r"[\s\-().]", "", value)
        if not re.fullmatch(r"\+?\d{10,15}", cleaned):
            raise ValueError("Enter a valid phone number (10 to 15 digits, optionally starting with +)")
        return cleaned


class AuthResponse(BaseModel):
    token: str
    user: UserOut
    onboarding_completed: bool


class PreferencesIn(BaseModel):
    location: str = Field(min_length=1, max_length=80)
    customLocation: str = Field(default="", max_length=80)
    interests: list[str] = Field(min_length=1, max_length=8)
    cameraType: str = Field(min_length=1, max_length=40)
    cameraModel: str = Field(default="", max_length=120)
    lensDetails: str = Field(default="", max_length=200)
    groupSize: str = Field(default="", max_length=60)
    experience: Literal["Beginner", "Intermediate", "Advanced", "Professional"]
    budget: Literal["Free events", "Paid events", "No preference"] = "No preference"


class PreferencesOut(BaseModel):
    preferences: PreferencesIn | None
    onboarding_completed: bool

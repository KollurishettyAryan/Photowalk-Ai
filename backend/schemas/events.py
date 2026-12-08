from datetime import date, time

from pydantic import BaseModel, Field, field_validator

STYLES = {"Street", "Nature", "Wildlife", "Portrait", "Architecture", "Travel", "Night", "Landscape"}
LEVELS = {"Beginner", "Intermediate", "Advanced", "Professional"}


class EventCreate(BaseModel):
    title: str = Field(min_length=5, max_length=120)
    description: str = Field(min_length=30, max_length=2000)
    city: str = Field(min_length=2, max_length=60)
    location: str = Field(min_length=2, max_length=160)
    date: date
    start_time: time
    end_time: time
    style: str
    level: str
    capacity: int = Field(ge=2, le=20)
    fee: int = Field(ge=0, le=5000)
    equipment: str = Field(default="", max_length=300)
    image_url: str | None = Field(default=None, max_length=200)

    @field_validator("title", "description", "city", "location", "equipment")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("style")
    @classmethod
    def valid_style(cls, value: str) -> str:
        if value not in STYLES:
            raise ValueError("Choose a valid photography style")
        return value

    @field_validator("level")
    @classmethod
    def valid_level(cls, value: str) -> str:
        if value not in LEVELS:
            raise ValueError("Choose a valid experience level")
        return value

    @field_validator("date")
    @classmethod
    def not_past(cls, value: date) -> date:
        if value < date.today():
            raise ValueError("The event date can't be in the past")
        return value

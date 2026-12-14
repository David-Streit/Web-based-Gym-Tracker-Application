from datetime import date

from pydantic import BaseModel, Field


class PersonalRecordCreate(BaseModel):
    exercise: str = Field(min_length=1, max_length=100, examples=["Bench press"])
    weight_kg: float = Field(gt=0, le=1000, examples=[80])
    recorded_date: date


class PersonalRecordUpdate(BaseModel):
    weight_kg: float = Field(gt=0, le=1000, examples=[82.5])
    recorded_date: date


class PersonalRecordOut(BaseModel):
    id: int
    exercise: str
    weight_kg: float
    date: date

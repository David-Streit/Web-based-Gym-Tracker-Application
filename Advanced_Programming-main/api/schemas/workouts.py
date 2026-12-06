from datetime import date

from pydantic import BaseModel, Field


class SetIn(BaseModel):
    weight_kg: float = Field(ge=0, le=1000, examples=[70.0])
    reps: int = Field(ge=1, le=1000, examples=[8])


class EntryIn(BaseModel):
    exercise_id: int
    sets: list[SetIn] = Field(min_length=1)


class WorkoutWrite(BaseModel):
    """Body for creating (POST) and replacing (PUT) a workout."""
    workout_date: date
    notes: str | None = Field(default=None, max_length=1000)
    muscle_ids: list[int] = Field(default_factory=list, description="Optional: trained muscle groups (heatmap)")
    entries: list[EntryIn] = Field(min_length=1)


class SetOut(BaseModel):
    set_number: int
    weight_kg: float
    reps: int


class EntryOut(BaseModel):
    exercise_id: int
    exercise_name: str
    sets: list[SetOut]


class WorkoutOut(BaseModel):
    id: int
    workout_date: date
    notes: str | None
    muscle_ids: list[int]
    muscle_names: list[str]
    entries: list[EntryOut]
    set_count: int
    total_volume_kg: float


class ExerciseCreate(BaseModel):
    name: str = Field(
        min_length=1,
        max_length=100,
    )

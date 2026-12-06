from datetime import date

from pydantic import BaseModel, Field


class SetIn(BaseModel):
    weight_kg: float | None = Field(default=None, ge=0, le=1000, examples=[70.0])
    reps: int | None = Field(default=None, ge=1, le=1000, examples=[8])


class EntryIn(BaseModel):
    exercise_id: int
    sets: list[SetIn] = Field(default_factory=list, description="Optional: leave empty to only record the exercise")


class WorkoutWrite(BaseModel):
    """Body for creating (POST) and replacing (PUT) a workout."""
    workout_date: date
    notes: str | None = Field(default=None, max_length=1000)
    muscle_ids: list[int] = Field(default_factory=list, description="Optional: trained muscle groups (heatmap)")
    entries: list[EntryIn] = Field(default_factory=list, description="Optional if muscle_ids is given")


class SetOut(BaseModel):
    set_number: int
    weight_kg: float | None
    reps: int | None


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
    trained_muscles: list[str] = Field(description="Ticked muscle groups plus the muscle groups of the exercises")
    entries: list[EntryOut]
    set_count: int
    total_volume_kg: float


class ExerciseCreate(BaseModel):
    name: str = Field(
        min_length=1,
        max_length=100,
    )
    muscle_group_id: int | None = None

from datetime import date

from pydantic import BaseModel, Field


class WeightEntryWrite(BaseModel):
    entry_date: date
    weight_kg: float = Field(gt=0, le=500, examples=[81.5])


class WeightEntryOut(BaseModel):
    id: int
    date: date
    weight_kg: float
    to_goal: str | None = None


class GoalWrite(BaseModel):
    goal_kg: float = Field(gt=0, le=500, examples=[75.0])


class BodyweightSummary(BaseModel):
    current_kg: float | None
    start_kg: float | None
    goal_kg: float | None
    remaining: str | None = Field(description='e.g. "Lose 3.5 kg"')
    progress: float | None = Field(description="0..1 from the first entry towards the goal")
    entries: list[WeightEntryOut]

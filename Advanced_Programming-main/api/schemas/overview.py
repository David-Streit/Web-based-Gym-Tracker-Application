"""Response models for the muscle group list and the weekly overview."""
from datetime import date

from pydantic import BaseModel, Field

from api.schemas.workouts import WorkoutOut


class MuscleOut(BaseModel):
    """One muscle group (reference data, the same for every user)."""
    id: int
    name: str = Field(examples=["Legs"])
    svg_key: str = Field(description="Key of the body region in the heatmap SVG", examples=["legs"])


class MuscleWeekOut(MuscleOut):
    """A muscle group with how often it was trained in the chosen week."""
    count: int = Field(ge=0, description="Number of workouts in this week that trained this muscle group")
    level: int = Field(
        ge=0,
        le=3,
        description="Heatmap level: 0 = not trained, 1 = once, 2 = twice, 3 = three or more times",
    )


class WeekOverviewOut(BaseModel):
    """One week (Monday to Sunday): its workouts and the muscle heatmap."""
    week_offset: int = Field(description="0 = this week, 1 = last week, 2 = the week before, ...")
    week_start: date = Field(description="Monday of the week")
    week_end: date = Field(description="Sunday of the week")
    workouts: list[WorkoutOut] = Field(description="Workouts of the week, Monday first")
    muscles: list[MuscleWeekOut]

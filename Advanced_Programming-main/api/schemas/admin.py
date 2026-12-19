"""Response models for the admin endpoints."""
from pydantic import BaseModel, Field


class AdminUserOut(BaseModel):
    """A normal (non-admin) account as the admin sees it in the user list."""
    id: int
    username: str = Field(examples=["anna"])
    workout_count: int = Field(ge=0, description="Number of workouts this user has logged")

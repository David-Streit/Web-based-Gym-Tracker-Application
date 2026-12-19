"""Muscle groups and weekly overview REST API.

Uses the same WorkoutService methods as the web page /workouts, so the API
and the page always show the same numbers.

These routes live in their own file on purpose: inside api/routes/workouts.py
a path like /api/workouts/week would be caught by /api/workouts/{workout_id}.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from api.dependencies import current_principal, current_user_id
from api.responses import NOT_SIGNED_IN, USER_ROUTER
from api.schemas.overview import MuscleOut, WeekOverviewOut
from services.permissions import Principal
from services.workout_service import WorkoutService

muscles_router = APIRouter(prefix="/api/muscles", tags=["Muscle groups"], responses=NOT_SIGNED_IN)
overview_router = APIRouter(prefix="/api/overview", tags=["Overview"], responses=USER_ROUTER)
workout_service = WorkoutService()


@muscles_router.get("", response_model=list[MuscleOut])
def list_muscles(principal: Annotated[Principal, Depends(current_principal)]):
    """All muscle groups. Reference data: any signed-in account may read it, admins included."""
    return workout_service.list_muscles()


@overview_router.get(
    "/week",
    response_model=WeekOverviewOut,
    responses={400: {"description": "Negative offset (future weeks are not available)"}},
)
def week_overview(
    user_id: Annotated[int, Depends(current_user_id)],
    offset: Annotated[int, Query(description="0 = this week, 1 = last week, 2 = the week before, ...")] = 0,
):
    """Workouts of one week (Monday to Sunday) and how often each muscle group was trained.

    - **offset**: 0 = this week, 1 = last week, 2 = the week before, and so on.
      A negative offset answers 400.
    - **level** of each muscle group: 0 = not trained, 1 = once, 2 = twice,
      3 = three or more times. **count** is the exact number of workouts.
    """
    try:
        return workout_service.week_overview(user_id, offset)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

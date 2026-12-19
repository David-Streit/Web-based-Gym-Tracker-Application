"""Workouts REST API. Uses the same WorkoutService methods as the web pages."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from api.dependencies import current_user_id
from api.responses import NOT_FOUND, RULE_BROKEN, USER_ROUTER
from api.schemas.workouts import WorkoutOut, WorkoutWrite
from services.errors import NotFoundError
from services.workout_service import WorkoutService

router = APIRouter(prefix="/api/workouts", tags=["Workouts"], responses=USER_ROUTER)
workout_service = WorkoutService()
UserId = Annotated[int, Depends(current_user_id)]


def _to_http(error: ValueError) -> HTTPException:
    if isinstance(error, NotFoundError):
        return HTTPException(status_code=404, detail="Workout not found")
    return HTTPException(status_code=400, detail=str(error))


@router.get("", response_model=list[WorkoutOut])
def list_workouts(user_id: UserId):
    """All workouts of the signed-in user, newest first."""
    return workout_service.list_workouts(user_id)


@router.get("/{workout_id}", response_model=WorkoutOut, responses=NOT_FOUND)
def get_workout(workout_id: int, user_id: UserId):
    try:
        return workout_service.get_workout(workout_id, user_id)
    except ValueError as error:
        raise _to_http(error)


@router.post("", response_model=WorkoutOut, status_code=status.HTTP_201_CREATED, responses=RULE_BROKEN)
def create_workout(workout: WorkoutWrite, user_id: UserId):
    try:
        workout_id = workout_service.log_workout(user_id, **workout.model_dump())
        return workout_service.get_workout(workout_id, user_id)
    except ValueError as error:
        raise _to_http(error)


@router.put("/{workout_id}", response_model=WorkoutOut, responses={**RULE_BROKEN, **NOT_FOUND})
def replace_workout(workout_id: int, workout: WorkoutWrite, user_id: UserId):
    """Replace date, notes, muscle groups and all sets of a workout."""
    try:
        workout_service.replace_workout(workout_id, user_id, **workout.model_dump())
        return workout_service.get_workout(workout_id, user_id)
    except ValueError as error:
        raise _to_http(error)


@router.delete("/{workout_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND)
def delete_workout(workout_id: int, user_id: UserId):
    try:
        workout_service.delete_workout(workout_id, user_id)
    except ValueError as error:
        raise _to_http(error)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

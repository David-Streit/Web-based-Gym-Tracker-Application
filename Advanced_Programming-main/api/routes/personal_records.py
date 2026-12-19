"""Personal records (PR) REST API. Uses the same WorkoutService methods as the /prs web page."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from api.dependencies import current_user_id
from api.responses import NOT_FOUND, RULE_BROKEN, USER_ROUTER
from api.schemas.personal_records import PersonalRecordCreate, PersonalRecordOut, PersonalRecordUpdate
from services.errors import NotFoundError
from services.workout_service import WorkoutService

router = APIRouter(prefix="/api/prs", tags=["Personal records"], responses=USER_ROUTER)
workout_service = WorkoutService()

# 401 without a valid token, 403 for admins (they do not track PRs, same as workouts).
UserId = Annotated[int, Depends(current_user_id)]


def _to_http(error: ValueError) -> HTTPException:
    if isinstance(error, NotFoundError):
        return HTTPException(status_code=404, detail="Personal record not found")
    return HTTPException(status_code=400, detail=str(error))


@router.get("", response_model=list[PersonalRecordOut])
def list_prs(user_id: UserId):
    """All of your personal records, newest first."""
    return workout_service.list_prs(user_id)


@router.get("/best", response_model=list[PersonalRecordOut])
def best_prs(user_id: UserId):
    """Your heaviest PR per exercise."""
    return workout_service.get_best_prs(user_id)


@router.post("", response_model=PersonalRecordOut, status_code=status.HTTP_201_CREATED, responses=RULE_BROKEN)
def create_pr(pr: PersonalRecordCreate, user_id: UserId):
    """Save a new PR. The date may not be in the future."""
    try:
        pr_id = workout_service.save_pr(user_id, pr.exercise, pr.weight_kg, pr.recorded_date)
    except ValueError as error:
        raise _to_http(error)
    return workout_service.get_pr_by_id(pr_id, user_id)


@router.get("/{pr_id}", response_model=PersonalRecordOut, responses=NOT_FOUND)
def get_pr(pr_id: int, user_id: UserId):
    """One PR. Another user's PR gives 404, like a missing one."""
    try:
        return workout_service.get_pr_by_id(pr_id, user_id)
    except ValueError as error:
        raise _to_http(error)


@router.put("/{pr_id}", response_model=PersonalRecordOut, responses={**RULE_BROKEN, **NOT_FOUND})
def update_pr(pr_id: int, pr: PersonalRecordUpdate, user_id: UserId):
    """Change the weight and date of a PR (the exercise stays the same)."""
    try:
        workout_service.update_pr(pr_id, user_id, pr.weight_kg, pr.recorded_date)
        return workout_service.get_pr_by_id(pr_id, user_id)
    except ValueError as error:
        raise _to_http(error)


@router.delete("/{pr_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND)
def delete_pr(pr_id: int, user_id: UserId):
    """Delete a PR."""
    try:
        workout_service.delete_pr(pr_id, user_id)
    except ValueError as error:
        raise _to_http(error)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

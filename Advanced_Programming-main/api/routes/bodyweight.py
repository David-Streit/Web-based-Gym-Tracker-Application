"""Bodyweight tracker REST API. Uses the same WeightService as the web page."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from api.dependencies import current_principal
from api.responses import NOT_FOUND, RULE_BROKEN, USER_ROUTER
from api.schemas.bodyweight import BodyweightSummary, GoalWrite, WeightEntryOut, WeightEntryWrite
from services.errors import NotFoundError
from services.permissions import TRACK_BODYWEIGHT, Principal
from services.weight_service import WeightService

router = APIRouter(prefix="/api/bodyweight", tags=["Bodyweight"], responses=USER_ROUTER)
weight_service = WeightService()


def bodyweight_user_id(principal: Annotated[Principal, Depends(current_principal)]) -> int:
    if TRACK_BODYWEIGHT not in principal.permissions:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin accounts cannot track bodyweight")
    return principal.id


UserId = Annotated[int, Depends(bodyweight_user_id)]


def _to_http(error: ValueError) -> HTTPException:
    if isinstance(error, NotFoundError):
        return HTTPException(status_code=404, detail="Entry not found")
    return HTTPException(status_code=400, detail=str(error))


@router.get("", response_model=BodyweightSummary)
def get_summary(user_id: UserId):
    """Current weight, goal, progress and the full history (newest first)."""
    return weight_service.summary(user_id)


@router.post("/entries", response_model=WeightEntryOut, status_code=status.HTTP_201_CREATED, responses=RULE_BROKEN)
def add_entry(entry: WeightEntryWrite, user_id: UserId):
    """Add an entry. An existing entry for the same date is replaced."""
    try:
        weight_service.add_entry(user_id, entry.entry_date, entry.weight_kg)
    except ValueError as error:
        raise _to_http(error)
    return next(e for e in weight_service.list_entries(user_id) if e["date"] == entry.entry_date)


@router.get("/entries/{entry_id}", response_model=WeightEntryOut, responses=NOT_FOUND)
def get_entry(entry_id: int, user_id: UserId):
    try:
        return weight_service.get_entry(entry_id, user_id)
    except ValueError as error:
        raise _to_http(error)


@router.put("/entries/{entry_id}", response_model=WeightEntryOut, responses={**RULE_BROKEN, **NOT_FOUND})
def update_entry(entry_id: int, entry: WeightEntryWrite, user_id: UserId):
    try:
        weight_service.update_entry(entry_id, user_id, entry.entry_date, entry.weight_kg)
        return weight_service.get_entry(entry_id, user_id)
    except ValueError as error:
        raise _to_http(error)


@router.delete("/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND)
def delete_entry(entry_id: int, user_id: UserId):
    try:
        weight_service.delete_entry(entry_id, user_id)
    except ValueError as error:
        raise _to_http(error)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/goal", response_model=BodyweightSummary, responses=RULE_BROKEN)
def set_goal(goal: GoalWrite, user_id: UserId):
    try:
        weight_service.set_goal(user_id, goal.goal_kg)
    except ValueError as error:
        raise _to_http(error)
    return weight_service.summary(user_id)

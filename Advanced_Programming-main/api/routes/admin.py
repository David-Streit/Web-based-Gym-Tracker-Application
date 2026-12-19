"""Admin REST API.

Same AdminService as the admin pages (/admin), so the rules are identical:

    no / invalid token            -> 401
    signed in without admin role  -> 403 (checked before the service is called)
    unknown user, or an entry that does not belong to that user -> 404
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from api.dependencies import current_admin_id
from api.responses import NOT_SIGNED_IN
from api.schemas.admin import AdminUserOut
from services.admin_service import AdminService
from services.errors import NotFoundError
from services.weight_service import WeightService
from services.workout_service import WorkoutService

router = APIRouter(prefix="/api/admin", tags=["Admin"])
admin_service = AdminService(WorkoutService(), WeightService())

ADMIN_ERRORS = {**NOT_SIGNED_IN, 403: {"description": "Signed in, but not an admin"}}


@router.get("/users", response_model=list[AdminUserOut], responses=ADMIN_ERRORS)
def list_users(
    admin_id: Annotated[int, Depends(current_admin_id)],
    q: Annotated[str, Query(description="Part of the username, case-insensitive")] = "",
):
    """Normal users (admins are never listed) with their number of workouts."""
    return admin_service.search_users(admin_id, q)


@router.delete(
    "/users/{username}/workouts/{workout_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={**ADMIN_ERRORS, 404: {"description": "User not found, or the workout is not theirs"}},
)
def delete_user_workout(username: str, workout_id: int, admin_id: Annotated[int, Depends(current_admin_id)]):
    """Delete one workout of a normal user (moderation / data correction)."""
    try:
        user = admin_service.get_user(admin_id, username)
        admin_service.delete_workout(admin_id, user["id"], workout_id)
    except NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    return Response(status_code=status.HTTP_204_NO_CONTENT)

from fastapi import APIRouter, Depends, HTTPException, status

from services.errors import NotFoundError
from services.workout_service import WorkoutService

from api.dependencies import current_user_id
from api.responses import NOT_FOUND, RULE_BROKEN, USER_ROUTER
from api.schemas.workouts import ExerciseCreate


router = APIRouter(
    prefix="/api/exercises",
    tags=["Exercises"],
    responses=USER_ROUTER,
)

workout_service = WorkoutService()


# GET all exercises belonging to the user
@router.get("")
def get_exercises(
    user_id: int = Depends(current_user_id),
):
    """Built-in exercises (unless hidden) and the user's own exercises."""
    return workout_service.list_available_exercises(user_id)


# CREATE an exercise
@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses=RULE_BROKEN,
)
def create_exercise(
    exercise: ExerciseCreate,
    user_id: int = Depends(current_user_id),
):
    try:
        exercise_id = workout_service.create_exercise(
            user_id=user_id,
            name=exercise.name,
            muscle_group_id=exercise.muscle_group_id,
        )

        return {
            "message": "Exercise created successfully",
            "id": exercise_id,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )


# DELETE an exercise
@router.delete("/{exercise_id}", responses={**RULE_BROKEN, **NOT_FOUND})
def delete_exercise(
    exercise_id: int,
    user_id: int = Depends(current_user_id),
):
    try:
        workout_service.delete_exercise(
            exercise_id=exercise_id,
            user_id=user_id,
        )

        return {
            "message": "Exercise deleted successfully",
        }

    except NotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Exercise not found",
        )
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )
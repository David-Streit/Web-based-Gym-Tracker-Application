from __future__ import annotations
from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from models.base import Base


class Exercise(Base):
    """
    An exercise a user can log sets for.

    user_id set   -> the user's own custom exercise
    user_id NULL  -> built-in exercise from the common catalog (visible to every
                     user unless they hid it, see HiddenExercise)
    """
    __tablename__ = "exercises"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    muscle_group_id: Mapped[int | None] = mapped_column(ForeignKey("muscle_groups.id"), nullable=True)

    user = relationship("User", back_populates="exercises")
    muscle = relationship("MuscleGroup")


class HiddenExercise(Base):
    """A built-in exercise that one user removed from their own list."""
    __tablename__ = "hidden_exercises"
    __table_args__ = (UniqueConstraint("user_id", "exercise_id", name="uq_hidden_exercise"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id", ondelete="CASCADE"), nullable=False)

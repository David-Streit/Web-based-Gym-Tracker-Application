from __future__ import annotations
from datetime import date
from typing import Any
from db.session import get_session
from models.weight_entry import WeightEntry, WeightGoal
from services.errors import NotFoundError, ValidationError

MAX_BODYWEIGHT_KG = 500.0

class WeightService:

    def add_entry(self, user_id: int, entry_date: date, weight_kg: float) -> None:
        # add or update a user's weight log for a specific date
        if weight_kg <= 0 or weight_kg > MAX_BODYWEIGHT_KG:
            raise ValidationError(f"Weight must be between 0 and {MAX_BODYWEIGHT_KG:g} kg.")
        if entry_date > date.today():
            raise ValidationError("Entry date cannot be in the future.")
        with get_session() as session:
            # find an existing entry for the same user and date
            existing = (
                session.query(WeightEntry)
                .filter(WeightEntry.user_id == user_id, WeightEntry.entry_date == entry_date)
                .first()
            )
            if existing:
                existing.weight_kg = weight_kg
            else:
                session.add(WeightEntry(user_id=user_id, entry_date=entry_date, weight_kg=weight_kg))
            session.commit()

    def list_entries(self, user_id: int) -> list[dict[str, Any]]:
        # retrieve all weight records for the user, newest first
        with get_session() as session:
            entries = (
                session.query(WeightEntry)
                .filter(WeightEntry.user_id == user_id)
                .order_by(WeightEntry.entry_date.desc())
                .all()
            )
            return [{"id": e.id, "date": e.entry_date, "weight_kg": e.weight_kg} for e in entries]

    def update_entry(self, entry_id: int, user_id: int, entry_date: date, weight_kg: float) -> None:
        # change date and/or weight of an existing entry belonging to the user
        if weight_kg <= 0 or weight_kg > MAX_BODYWEIGHT_KG:
            raise ValidationError(f"Weight must be between 0 and {MAX_BODYWEIGHT_KG:g} kg.")
        if entry_date > date.today():
            raise ValidationError("Entry date cannot be in the future.")
        with get_session() as session:
            entry = (
                session.query(WeightEntry)
                .filter(WeightEntry.id == entry_id, WeightEntry.user_id == user_id)
                .first()
            )
            if entry is None:
                raise NotFoundError("Entry not found.")
            clash = (
                session.query(WeightEntry)
                .filter(
                    WeightEntry.user_id == user_id,
                    WeightEntry.entry_date == entry_date,
                    WeightEntry.id != entry_id,
                )
                .first()
            )
            if clash:
                raise ValidationError("There is already a weight entry for this date.")
            entry.entry_date = entry_date
            entry.weight_kg = weight_kg
            session.commit()

    def delete_entry(self, entry_id: int, user_id: int) -> None:
        # remove a specific weight log belonging to the user
        with get_session() as session:
            entry = (
                session.query(WeightEntry)
                .filter(WeightEntry.id == entry_id, WeightEntry.user_id == user_id)
                .first()
            )
            if entry is None:
                raise NotFoundError("Entry not found.")
            session.delete(entry)
            session.commit()

    def set_goal(self, user_id: int, goal_kg: float) -> None:
        # record or update the user's target weight goal
        if goal_kg <= 0 or goal_kg > MAX_BODYWEIGHT_KG:
            raise ValidationError(f"Goal weight must be between 0 and {MAX_BODYWEIGHT_KG:g} kg.")
        with get_session() as session:
            goal = (
                session.query(WeightGoal)
                .filter(WeightGoal.user_id == user_id)
                .first()
            )
            if goal:
                goal.goal_kg = goal_kg
            else:
                session.add(WeightGoal(user_id=user_id, goal_kg=goal_kg))
            session.commit()

    def get_goal(self, user_id: int) -> float | None:
        # fetch the current saved weight goal for the user
        with get_session() as session:
            goal = (
                session.query(WeightGoal)
                .filter(WeightGoal.user_id == user_id)
                .first()
            )
            return goal.goal_kg if goal else None

    def get_entry(self, entry_id: int, user_id: int) -> dict[str, Any]:
        with get_session() as session:
            e = (
                session.query(WeightEntry)
                .filter(WeightEntry.id == entry_id, WeightEntry.user_id == user_id)
                .first()
            )
            if e is None:
                raise NotFoundError("Entry not found.")
            return {"id": e.id, "date": e.entry_date, "weight_kg": e.weight_kg}

    @staticmethod
    def _goal_text(weight: float | None, goal: float | None) -> str | None:
        if weight is None or goal is None:
            return None
        diff = round(weight - goal, 1)
        if diff > 0:
            return f"Lose {diff:g} kg"
        if diff < 0:
            return f"Gain {abs(diff):g} kg"
        return "Goal reached!"

    def summary(self, user_id: int) -> dict[str, Any]:
        """
        Everything the bodyweight tracker shows (same numbers as the NiceGUI page):
        current = latest entry, start = first entry, goal, text to the goal,
        progress (0..1) from start towards the goal, and the history with the
        distance to the goal per entry. Used by the web page and the REST API.
        """
        entries = self.list_entries(user_id)
        goal = self.get_goal(user_id)
        current = entries[0]["weight_kg"] if entries else None
        start = entries[-1]["weight_kg"] if entries else None

        progress = None
        if current is not None and start is not None and goal is not None:
            if start != goal:
                progress = max(0.0, min(1.0, 1.0 - abs(current - goal) / abs(start - goal)))
            else:
                progress = 1.0

        return {
            "current_kg": current,
            "start_kg": start,
            "goal_kg": goal,
            "remaining": self._goal_text(current, goal),
            "progress": progress,
            "entries": [{**e, "to_goal": self._goal_text(e["weight_kg"], goal)} for e in entries],
        }

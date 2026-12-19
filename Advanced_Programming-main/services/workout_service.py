from __future__ import annotations
from datetime import date, timedelta
from typing import Any
from db.session import get_session
from models.muscle_group import MuscleGroup
from models.session_muscle import SessionMuscle
from models.workout_session import WorkoutSession
from sqlalchemy import and_, or_
from models.exercise import Exercise, HiddenExercise
from utils.dates import week_range
from models.workout_set import WorkoutSet
from services.errors import NotFoundError, ValidationError

MAX_WEIGHT_KG = 1000.0
MAX_REPS = 1000
MAX_NOTES_LENGTH = 1000

class WorkoutService:
    """
    MVP: Workouts = date + notes + selected muscle groups.
    """

    # muscles
    def list_muscles(self) -> list[dict[str, Any]]:
        with get_session() as session:
            muscles = session.query(MuscleGroup).order_by(MuscleGroup.id.asc()).all()
            return [{"id": m.id, "name": m.name, "svg_key": m.svg_key} for m in muscles]

    #Sessions
    def create_session(
        self,
        user_id: int,
        workout_date: date,
        notes: str | None,
        muscle_ids: list[int],
    ) -> int:
        if not muscle_ids:
            raise ValueError("Select at least one muscle group.")
#Date Validation
        if workout_date > date.today():
            raise ValueError("Workout date cannot be in the future.")

        with get_session() as session:
            existing_session = session.query(WorkoutSession).filter(
                WorkoutSession.user_id == user_id,
                WorkoutSession.workout_date == workout_date
            ).first()
            
            if existing_session:
                raise ValueError("You already have a tracked training for this day.")

            ws = WorkoutSession(user_id=user_id, workout_date=workout_date, notes=notes)
            session.add(ws)
            session.commit()
            session.refresh(ws)

            # Create join rows (session <-> muscle)
            for mid in set(muscle_ids):
                link = SessionMuscle(workout_session_id=ws.id, muscle_group_id=mid)
                session.add(link)

            session.commit()
            return ws.id
        
    def list_sessions(self, user_id: int, limit: int = 20) -> list[dict[str, Any]]:
        """
        Returns list of dicts:
        {id, date, notes, muscle_names[]}
        """
        with get_session() as session:
            sessions = (
                session.query(WorkoutSession)
                .filter(WorkoutSession.user_id == user_id)
                .order_by(WorkoutSession.workout_date.desc(), WorkoutSession.id.desc())
                .limit(limit)
                .all()
            )

            result: list[dict[str, Any]] = []
            for ws in sessions:
                muscle_names = (
                    session.query(MuscleGroup.name)
                    .join(SessionMuscle, SessionMuscle.muscle_group_id == MuscleGroup.id)
                    .filter(SessionMuscle.workout_session_id == ws.id)
                    .order_by(MuscleGroup.id.asc())
                    .all()
                )
                # muscle_names is list of tuples [(name,), ...]
                names = [mn[0] for mn in muscle_names]

                result.append(
                    {
                        "id": ws.id,
                        "date": ws.workout_date,
                        "notes": ws.notes,
                        "muscle_names": names,
                    }
                )

            return result

    def delete_session(self, session_id: int, user_id: int) -> None:
        with get_session() as session:
            ws = (
                session.query(WorkoutSession)
                .filter(WorkoutSession.id == session_id, WorkoutSession.user_id == user_id)
                .first()
            )
            if ws is None:
                raise ValueError("Workout not found (or not yours).")

            session.delete(ws)
            session.commit()

    def list_sessions_in_range(
        self,
        user_id: int,
        start_date: date,
        end_date: date,
    ) -> list[dict[str, Any]]:
        """
        Used by MuscleMapService. Inclusive range: start_date..end_date
        """
        with get_session() as session:
            sessions = (
                session.query(WorkoutSession)
                .filter(
                    WorkoutSession.user_id == user_id,
                    WorkoutSession.workout_date >= start_date,
                    WorkoutSession.workout_date <= end_date,
                )
                .order_by(WorkoutSession.workout_date.asc(), WorkoutSession.id.asc())
                .all()
            )

            result: list[dict[str, Any]] = []
            for ws in sessions:
                muscle_names = (
                    session.query(MuscleGroup.name)
                    .join(SessionMuscle, SessionMuscle.muscle_group_id == MuscleGroup.id)
                    .filter(SessionMuscle.workout_session_id == ws.id)
                    .order_by(MuscleGroup.id.asc())
                    .all()
                )
                names = [mn[0] for mn in muscle_names]

                result.append(
                    {
                        "id": ws.id,
                        "date": ws.workout_date,
                        "notes": ws.notes,
                        "muscle_names": names,
                    }
                )
            return result
        
    def get_session_by_id(self, session_id: int, user_id: int) -> dict:
        with get_session() as session:
            ws = (
                session.query(WorkoutSession)
                .filter(
                    WorkoutSession.id == session_id,
                    WorkoutSession.user_id == user_id,
                )
                .first()
            )

            if ws is None:
                raise ValueError("Workout not found.")

            muscle_links = (
                session.query(SessionMuscle.muscle_group_id)
                .filter(SessionMuscle.workout_session_id == ws.id)
                .all()
            )

            muscle_ids = [m[0] for m in muscle_links]

            return {
                "id": ws.id,
                "date": ws.workout_date,
                "notes": ws.notes,
                "muscle_ids": muscle_ids,
            }


    def update_session(
        self,
        session_id: int,
        user_id: int,
        workout_date: date,
        notes: str | None,
        muscle_ids: list[int],
    ) -> None:
        if not muscle_ids:
            raise ValueError("Select at least one muscle group.")
        # same rules as create_session
        if workout_date > date.today():
            raise ValueError("Workout date cannot be in the future.")

        with get_session() as session:
            ws = (
                session.query(WorkoutSession)
                .filter(
                    WorkoutSession.id == session_id,
                    WorkoutSession.user_id == user_id,
                )
                .first()
            )

            if ws is None:
                raise ValueError("Workout not found.")

            # another workout of this user on the new date? (ignore this one)
            duplicate = (
                session.query(WorkoutSession)
                .filter(
                    WorkoutSession.user_id == user_id,
                    WorkoutSession.workout_date == workout_date,
                    WorkoutSession.id != session_id,
                )
                .first()
            )
            if duplicate:
                raise ValueError("You already have a tracked training for this day.")

            ws.workout_date = workout_date
            ws.notes = notes

            session.query(SessionMuscle).filter(
                SessionMuscle.workout_session_id == ws.id
            ).delete()

            for mid in set(muscle_ids):
                session.add(SessionMuscle(
                    workout_session_id=ws.id,
                    muscle_group_id=mid,
                ))

            session.commit()

    def get_last_workout_date(self, user_id: int) -> date | None:
        """Retrieves only the date of the most recent workout session."""
        with get_session() as session:
            ws = (
                session.query(WorkoutSession)
                .filter(WorkoutSession.user_id == user_id)
                .order_by(WorkoutSession.workout_date.desc(), WorkoutSession.id.desc())
                .first()
            )
            return ws.workout_date if ws else None
    
    #Custom Exercises
    def list_exercises(self, user_id: int) -> list[dict[str, Any]]:
        with get_session() as session:
            exercises = (
                session.query(Exercise)
                .filter(Exercise.user_id == user_id)
                .order_by(Exercise.id.asc())
                .all()
            )
            return [{"id": e.id, "name": e.name} for e in exercises]

    def create_exercise(self, user_id: int, name: str, muscle_group_id: int | None = None) -> int:
        name = (name or "").strip()
        if not name:
            raise ValidationError("Exercise name cannot be empty.")
        if len(name) > 100:
            raise ValidationError("Exercise name can be at most 100 characters.")

        with get_session() as session:
            # Check if exercise already exists for this user
            existing = (
                session.query(Exercise)
                .filter(Exercise.user_id == user_id, Exercise.name == name)
                .first()
            )
            if existing:
                raise ValidationError(f"Exercise '{name}' already exists.")
            if muscle_group_id is not None and session.get(MuscleGroup, muscle_group_id) is None:
                raise ValidationError("Unknown muscle group.")

            exercise = Exercise(user_id=user_id, name=name, muscle_group_id=muscle_group_id)
            session.add(exercise)
            session.commit()
            session.refresh(exercise)
            return exercise.id

    def delete_exercise(self, exercise_id: int, user_id: int) -> None:
        """
        Custom exercise -> deleted (blocked if it is used in a logged workout).
        Built-in exercise -> hidden for this user only; logged workouts keep it.
        """
        with get_session() as session:
            exercise = session.get(Exercise, exercise_id)
            if exercise is None or exercise.user_id not in (None, user_id):
                raise NotFoundError("Exercise not found.")

            if exercise.user_id is None:
                already = session.query(HiddenExercise).filter(
                    HiddenExercise.user_id == user_id, HiddenExercise.exercise_id == exercise_id
                ).first()
                if already is not None:
                    raise NotFoundError("Exercise not found.")
                session.add(HiddenExercise(user_id=user_id, exercise_id=exercise_id))
                session.commit()
                return

            used = session.query(WorkoutSet).filter(WorkoutSet.exercise_id == exercise_id).first()
            if used is not None:
                raise ValidationError("This exercise is used in logged workouts and cannot be deleted.")

            session.delete(exercise)
            session.commit()

    def _available_exercises_query(self, session, user_id: int):
        hidden = session.query(HiddenExercise.exercise_id).filter(HiddenExercise.user_id == user_id)
        return session.query(Exercise).filter(
            or_(
                Exercise.user_id == user_id,
                and_(Exercise.user_id.is_(None), Exercise.id.not_in(hidden)),
            )
        )

    def list_available_exercises(self, user_id: int) -> list[dict[str, Any]]:
        """Built-in (not hidden) + the user's own exercises, sorted by muscle group and name."""
        with get_session() as session:
            rows = self._available_exercises_query(session, user_id).all()
            result = [
                {
                    "id": e.id,
                    "name": e.name,
                    "muscle_group_id": e.muscle_group_id,
                    "muscle_name": e.muscle.name if e.muscle else "Other",
                    "is_default": e.user_id is None,
                }
                for e in rows
            ]
            order = {m["name"]: m["id"] for m in self.list_muscles()}
            result.sort(key=lambda e: (order.get(e["muscle_name"], 99), e["name"].lower()))
            return result

    # ------------------------------------------------------------------
    # Personal records (PRs). Used by the web page (/prs), the REST API
    # (/api/prs) and AdminService. Every query filters by user_id, so another
    # user's PR behaves exactly like a missing one (NotFoundError -> 404).
    # ------------------------------------------------------------------
    @staticmethod
    def _check_pr_input(weight_kg: float, recorded_date: date) -> None:
        if weight_kg <= 0 or weight_kg > MAX_WEIGHT_KG:
            raise ValidationError(f"Weight must be between 0 and {MAX_WEIGHT_KG:g} kg.")
        if recorded_date > date.today():
            raise ValidationError("PR date cannot be in the future.")

    @staticmethod
    def _pr_to_dict(pr) -> dict[str, Any]:
        return {"id": pr.id, "exercise": pr.exercise_name, "weight_kg": pr.weight_kg, "date": pr.recorded_date}

    @staticmethod
    def _own_pr(session, pr_id: int, user_id: int):
        from models.personal_record import PersonalRecord
        pr = (
            session.query(PersonalRecord)
            .filter(PersonalRecord.id == pr_id, PersonalRecord.user_id == user_id)
            .first()
        )
        if pr is None:
            raise NotFoundError("Personal record not found.")
        return pr

    def save_pr(self, user_id: int, exercise_name: str, weight_kg: float, recorded_date: date) -> int:
        """Store a new PR and return its id."""
        from models.personal_record import PersonalRecord
        exercise_name = (exercise_name or "").strip()
        if not exercise_name:
            raise ValidationError("Exercise name cannot be empty.")
        if len(exercise_name) > 100:
            raise ValidationError("Exercise name must be at most 100 characters.")
        self._check_pr_input(weight_kg, recorded_date)
        with get_session() as session:
            pr = PersonalRecord(
                user_id=user_id,
                exercise_name=exercise_name,
                weight_kg=weight_kg,
                recorded_date=recorded_date,
            )
            session.add(pr)
            session.commit()
            session.refresh(pr)
            return pr.id

    def list_prs(self, user_id: int) -> list[dict[str, Any]]:
        """All PRs of the user, newest first."""
        from models.personal_record import PersonalRecord
        with get_session() as session:
            records = (
                session.query(PersonalRecord)
                .filter(PersonalRecord.user_id == user_id)
                .order_by(PersonalRecord.recorded_date.desc(), PersonalRecord.id.desc())
                .all()
            )
            return [self._pr_to_dict(r) for r in records]

    def get_best_prs(self, user_id: int) -> list[dict]:
        """The heaviest PR per exercise (on a tie: the most recent one)."""
        from models.personal_record import PersonalRecord
        with get_session() as session:
            records = (
                session.query(PersonalRecord)
                .filter(PersonalRecord.user_id == user_id)
                .order_by(
                    PersonalRecord.exercise_name.asc(),
                    PersonalRecord.weight_kg.desc(),
                    PersonalRecord.recorded_date.desc(),
                )
                .all()
            )
            seen = {}
            for r in records:
                if r.exercise_name not in seen:
                    seen[r.exercise_name] = self._pr_to_dict(r)
            return list(seen.values())

    def get_all_prs_by_exercise(self, user_id: int) -> dict[str, list[dict]]:
        from models.personal_record import PersonalRecord
        with get_session() as session:
            records = (
                session.query(PersonalRecord)
                .filter(PersonalRecord.user_id == user_id)
                .order_by(
                    PersonalRecord.exercise_name.asc(),
                    PersonalRecord.recorded_date.asc(),
                )
                .all()
            )
            grouped: dict[str, list[dict]] = {}
            for r in records:
                grouped.setdefault(r.exercise_name, []).append({
                    "id": r.id,
                    "weight_kg": r.weight_kg,
                    "date": r.recorded_date,
                })
            return grouped

    def get_pr_by_id(self, pr_id: int, user_id: int) -> dict:
        with get_session() as session:
            return self._pr_to_dict(self._own_pr(session, pr_id, user_id))

    def update_pr(self, pr_id: int, user_id: int, weight_kg: float, recorded_date: date) -> None:
        self._check_pr_input(weight_kg, recorded_date)
        with get_session() as session:
            pr = self._own_pr(session, pr_id, user_id)
            pr.weight_kg = weight_kg
            pr.recorded_date = recorded_date
            session.commit()

    def delete_pr(self, pr_id: int, user_id: int) -> None:
        with get_session() as session:
            session.delete(self._own_pr(session, pr_id, user_id))
            session.commit()

    # ------------------------------------------------------------------
    # Workouts with exercises and sets (web edition).
    # Used by BOTH the Jinja pages (web/pages.py) and the REST API
    # (api/routes/workouts.py), so the business rules live only here.
    #
    # entries = [{"exercise_id": 12, "sets": [{"weight_kg": 70.0, "reps": 8}, ...]}, ...]
    # Everything is optional except: a workout needs at least one muscle group
    # or one exercise. An exercise may have no sets, and a set may leave out
    # weight and/or reps.
    # ------------------------------------------------------------------
    def _check_workout_input(self, workout_date: date, notes: str | None) -> str | None:
        if workout_date > date.today():
            raise ValidationError("Workout date cannot be in the future.")
        notes = (notes or "").strip() or None
        if notes and len(notes) > MAX_NOTES_LENGTH:
            raise ValidationError(f"Notes can be at most {MAX_NOTES_LENGTH} characters.")
        return notes

    def _build_sets(self, session, user_id: int, entries: list[dict[str, Any]]) -> list[WorkoutSet]:
        sets: list[WorkoutSet] = []
        allowed_ids = {e.id for e in self._available_exercises_query(session, user_id).all()}
        # Exercises already used in this user's workouts stay allowed (e.g. a hidden built-in one).
        allowed_ids |= {
            row[0] for row in session.query(WorkoutSet.exercise_id)
            .join(WorkoutSession, WorkoutSession.id == WorkoutSet.workout_session_id)
            .filter(WorkoutSession.user_id == user_id).all()
        }
        for entry in entries or []:
            exercise_id = entry.get("exercise_id")
            if exercise_id not in allowed_ids:
                # Another user's exercise is treated like a missing one.
                raise ValidationError("Exercise not found. Choose one from your list.")
            given = [s for s in (entry.get("sets") or []) if s.get("reps") is not None or s.get("weight_kg") is not None]
            if not given:
                # Exercise done, no details recorded.
                sets.append(WorkoutSet(exercise_id=exercise_id, set_number=1, weight_kg=None, reps=None))
                continue
            for number, s in enumerate(given, start=1):
                reps, weight = s.get("reps"), s.get("weight_kg")
                if reps is not None and (not isinstance(reps, int) or reps <= 0 or reps > MAX_REPS):
                    raise ValidationError(f"Reps must be a whole number between 1 and {MAX_REPS}.")
                if weight is not None and (weight < 0 or weight > MAX_WEIGHT_KG):
                    raise ValidationError(f"Weight must be between 0 and {MAX_WEIGHT_KG:g} kg.")
                sets.append(WorkoutSet(
                    exercise_id=exercise_id, set_number=number,
                    weight_kg=float(weight) if weight is not None else None, reps=reps,
                ))
        return sets

    def _check_muscles(self, session, muscle_ids: list[int] | None) -> list[int]:
        muscle_ids = sorted(set(muscle_ids or []))
        if muscle_ids:
            known = {m[0] for m in session.query(MuscleGroup.id).filter(MuscleGroup.id.in_(muscle_ids)).all()}
            if known != set(muscle_ids):
                raise ValidationError("Unknown muscle group.")
        return muscle_ids

    def _check_one_per_day(self, session, user_id: int, workout_date: date, exclude_id: int | None = None) -> None:
        q = session.query(WorkoutSession).filter(
            WorkoutSession.user_id == user_id, WorkoutSession.workout_date == workout_date
        )
        if exclude_id is not None:
            q = q.filter(WorkoutSession.id != exclude_id)
        if q.first():
            raise ValidationError("You already have a tracked training for this day.")

    @staticmethod
    def _require_content(sets: list[WorkoutSet], muscle_ids: list[int]) -> None:
        if not sets and not muscle_ids:
            raise ValidationError("Choose at least one muscle group or one exercise.")

    def log_workout(
        self,
        user_id: int,
        workout_date: date,
        notes: str | None,
        entries: list[dict[str, Any]] | None = None,
        muscle_ids: list[int] | None = None,
    ) -> int:
        """Create a workout session with its sets. Returns the new id."""
        notes = self._check_workout_input(workout_date, notes)
        with get_session() as session:
            sets = self._build_sets(session, user_id, entries or [])
            muscle_ids = self._check_muscles(session, muscle_ids)
            self._require_content(sets, muscle_ids)
            self._check_one_per_day(session, user_id, workout_date)

            ws = WorkoutSession(user_id=user_id, workout_date=workout_date, notes=notes)
            ws.sets = sets
            ws.session_muscles = [SessionMuscle(muscle_group_id=mid) for mid in muscle_ids]
            session.add(ws)
            session.commit()
            return ws.id

    def replace_workout(
        self,
        session_id: int,
        user_id: int,
        workout_date: date,
        notes: str | None,
        entries: list[dict[str, Any]] | None = None,
        muscle_ids: list[int] | None = None,
    ) -> None:
        """Update date, notes, muscles and replace all sets of one of the user's workouts."""
        notes = self._check_workout_input(workout_date, notes)
        with get_session() as session:
            ws = self._own_session(session, session_id, user_id)
            sets = self._build_sets(session, user_id, entries or [])
            muscle_ids = self._check_muscles(session, muscle_ids)
            self._require_content(sets, muscle_ids)
            self._check_one_per_day(session, user_id, workout_date, exclude_id=session_id)

            ws.workout_date = workout_date
            ws.notes = notes
            ws.sets = sets
            ws.session_muscles = [SessionMuscle(muscle_group_id=mid) for mid in muscle_ids]
            session.commit()

    def delete_workout(self, session_id: int, user_id: int) -> None:
        with get_session() as session:
            session.delete(self._own_session(session, session_id, user_id))
            session.commit()

    def _own_session(self, session, session_id: int, user_id: int) -> WorkoutSession:
        """Ownership check: another user's workout looks exactly like a missing one."""
        ws = (
            session.query(WorkoutSession)
            .filter(WorkoutSession.id == session_id, WorkoutSession.user_id == user_id)
            .first()
        )
        if ws is None:
            raise NotFoundError("Workout not found.")
        return ws

    @staticmethod
    def _workout_to_dict(ws: WorkoutSession) -> dict[str, Any]:
        entries: dict[int, dict[str, Any]] = {}
        volume = 0.0
        set_count = 0
        for s in ws.sets:
            entry = entries.setdefault(
                s.exercise_id,
                {"exercise_id": s.exercise_id, "exercise_name": s.exercise.name, "sets": []},
            )
            if s.reps is None and s.weight_kg is None:
                continue  # exercise without details
            entry["sets"].append({"set_number": s.set_number, "weight_kg": s.weight_kg, "reps": s.reps})
            set_count += 1
            if s.reps and s.weight_kg:
                volume += s.weight_kg * s.reps

        selected = sorted((sm.muscle for sm in ws.session_muscles), key=lambda m: m.id)
        # Muscles for the heatmap: ticked muscle groups + muscle groups of the exercises.
        trained = {m.id: m for m in selected}
        for s in ws.sets:
            if s.exercise.muscle is not None:
                trained.setdefault(s.exercise.muscle.id, s.exercise.muscle)
        trained_sorted = [trained[k] for k in sorted(trained)]
        return {
            "id": ws.id,
            "workout_date": ws.workout_date,
            "notes": ws.notes,
            "muscle_ids": [m.id for m in selected],
            "muscle_names": [m.name for m in selected],
            "trained_muscles": [m.name for m in trained_sorted],
            "trained_muscle_keys": [m.svg_key for m in trained_sorted],
            "entries": list(entries.values()),
            "set_count": set_count,
            "total_volume_kg": round(volume, 1),
        }

    def get_workout(self, session_id: int, user_id: int) -> dict[str, Any]:
        with get_session() as session:
            return self._workout_to_dict(self._own_session(session, session_id, user_id))

    def list_workouts(
        self,
        user_id: int,
        limit: int = 50,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[dict[str, Any]]:
        with get_session() as session:
            q = session.query(WorkoutSession).filter(WorkoutSession.user_id == user_id)
            if start_date is not None:
                q = q.filter(WorkoutSession.workout_date >= start_date)
            if end_date is not None:
                q = q.filter(WorkoutSession.workout_date <= end_date)
            sessions = q.order_by(WorkoutSession.workout_date.desc(), WorkoutSession.id.desc()).limit(limit).all()
            return [self._workout_to_dict(ws) for ws in sessions]

    def week_overview(self, user_id: int, week_offset: int = 0) -> dict[str, Any]:
        """
        Workouts of one week (Monday-Sunday) and how often each muscle group was
        trained. week_offset 0 = this week, 1 = last week, ...
        level: 0 = not trained, 1 = once, 2 = twice, 3 = three times or more.
        """
        if week_offset < 0:
            raise ValidationError("Future weeks are not available.")
        week_start, week_end = week_range(date.today() - timedelta(weeks=week_offset))
        workouts = self.list_workouts(user_id, limit=100, start_date=week_start, end_date=week_end)
        workouts.reverse()  # Monday first

        counts: dict[str, int] = {}
        for w in workouts:
            for key in w["trained_muscle_keys"]:
                counts[key] = counts.get(key, 0) + 1
        muscles = [
            {**m, "count": counts.get(m["svg_key"], 0), "level": min(counts.get(m["svg_key"], 0), 3)}
            for m in self.list_muscles()
        ]
        return {
            "week_offset": week_offset,
            "week_start": week_start,
            "week_end": week_end,
            "workouts": workouts,
            "muscles": muscles,
            "levels": {m["svg_key"]: m["level"] for m in muscles},
        }

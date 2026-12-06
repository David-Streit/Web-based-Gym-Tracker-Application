from __future__ import annotations
import os
from pathlib import Path
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from models.base import Base

# Default admin login (override with ADMIN_USERNAME / ADMIN_PASSWORD)
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "admin123"

def _database_url() -> str:
    # Put SQLite file into ./data/gym_tracker.db
    data_dir = Path(__file__).resolve().parents[1] / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "gym_tracker.db"
    return f"sqlite:///{db_path}"

_ENGINE: Engine | None = None

def get_engine() -> Engine:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = create_engine(
            _database_url(),
            echo=False,
            future=True,
        )
    return _ENGINE

def init_db() -> None:
    """Create tables and seed default data."""
    engine = get_engine()

    # Import models so SQLAlchemy knows them before create_all()
    from models.user import User  # noqa: F401
    from models.workout_session import WorkoutSession  # noqa: F401
    from models.muscle_group import MuscleGroup  # noqa: F401
    from models.session_muscle import SessionMuscle  # noqa: F401
    from models.exercise import Exercise, HiddenExercise  # noqa: F401
    from models.personal_record import PersonalRecord  # noqa: F401
    from models.weight_entry import WeightEntry, WeightGoal  # noqa: F401
    from models.workout_set import WorkoutSet  # noqa: F401

    # Older databases: exercises.user_id was NOT NULL and there was no muscle_group_id.
    # Must run before create_all() (it may rebuild the exercises table).
    _migrate_exercises_table(engine)
    _migrate_workout_sets_table(engine)

    Base.metadata.create_all(engine)

    # Existing databases were created before the is_admin column existed.
    # create_all() does not alter tables, so add the column if it is missing.
    _ensure_is_admin_column(engine)

    # Seed muscles once
    from db.session import get_session
    from models.muscle_group import MuscleGroup

    #Muscles to be trained
    default_muscles = [
        ("Legs", "legs"),
        ("Chest", "chest"),
        ("Back", "back"),
        ("Shoulders", "shoulders"),
        ("Biceps", "biceps"),
        ("Triceps", "triceps"),
        ("Abs", "abs"),
    ]

    with get_session() as session:
        if session.query(MuscleGroup).count() == 0:
            session.add_all([MuscleGroup(name=n, svg_key=k) for n, k in default_muscles])
            session.commit()

    _seed_admin_user()
    _seed_default_exercises()


def _migrate_exercises_table(engine: Engine) -> None:
    insp = inspect(engine)
    if not insp.has_table("exercises"):
        return
    cols = {c["name"]: c for c in insp.get_columns("exercises")}
    if "muscle_group_id" in cols and cols["user_id"]["nullable"]:
        return
    # SQLite cannot drop NOT NULL with ALTER TABLE, so rebuild the table and keep the ids.
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE exercises RENAME TO exercises_old"))
        conn.execute(text(
            "CREATE TABLE exercises ("
            " id INTEGER NOT NULL PRIMARY KEY,"
            " user_id INTEGER REFERENCES users(id),"
            " name VARCHAR(100) NOT NULL,"
            " muscle_group_id INTEGER REFERENCES muscle_groups(id))"
        ))
        conn.execute(text("INSERT INTO exercises (id, user_id, name) SELECT id, user_id, name FROM exercises_old"))
        conn.execute(text("DROP TABLE exercises_old"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_exercises_user_id ON exercises (user_id)"))


def _migrate_workout_sets_table(engine: Engine) -> None:
    # weight_kg / reps became optional. Rebuild if the old NOT NULL version exists.
    insp = inspect(engine)
    if not insp.has_table("workout_sets"):
        return
    cols = {c["name"]: c for c in insp.get_columns("workout_sets")}
    if cols["reps"]["nullable"] and cols["weight_kg"]["nullable"]:
        return
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE workout_sets RENAME TO workout_sets_old"))
        conn.execute(text(
            "CREATE TABLE workout_sets ("
            " id INTEGER NOT NULL PRIMARY KEY,"
            " workout_session_id INTEGER NOT NULL REFERENCES workout_sessions(id) ON DELETE CASCADE,"
            " exercise_id INTEGER NOT NULL REFERENCES exercises(id),"
            " set_number INTEGER NOT NULL,"
            " weight_kg FLOAT,"
            " reps INTEGER)"
        ))
        conn.execute(text("INSERT INTO workout_sets SELECT id, workout_session_id, exercise_id, set_number, weight_kg, reps FROM workout_sets_old"))
        conn.execute(text("DROP TABLE workout_sets_old"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_workout_sets_workout_session_id ON workout_sets (workout_session_id)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_workout_sets_exercise_id ON workout_sets (exercise_id)"))


def _seed_default_exercises() -> None:
    """Add missing built-in exercises (user_id NULL). Safe to run on every start."""
    from db.default_exercises import DEFAULT_EXERCISES
    from db.session import get_session
    from models.exercise import Exercise
    from models.muscle_group import MuscleGroup

    with get_session() as session:
        muscle_ids = {m.name: m.id for m in session.query(MuscleGroup).all()}
        existing = {e.name for e in session.query(Exercise).filter(Exercise.user_id.is_(None)).all()}
        new = [
            Exercise(user_id=None, name=name, muscle_group_id=muscle_ids.get(muscle))
            for name, muscle in DEFAULT_EXERCISES
            if name not in existing
        ]
        if new:
            session.add_all(new)
            session.commit()


def _ensure_is_admin_column(engine: Engine) -> None:
    columns = {c["name"] for c in inspect(engine).get_columns("users")}
    if "is_admin" not in columns:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE users ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT 0"))


def _seed_admin_user() -> None:
    """
    Create the admin account once. Credentials can be set with the
    environment variables ADMIN_USERNAME and ADMIN_PASSWORD.
    An existing normal user with the same name is never promoted.
    """
    from db.session import get_session
    from models.user import User
    from utils.security import hash_password

    username = os.environ.get("ADMIN_USERNAME", DEFAULT_ADMIN_USERNAME)
    password = os.environ.get("ADMIN_PASSWORD", DEFAULT_ADMIN_PASSWORD)

    with get_session() as session:
        if session.query(User).filter(User.is_admin.is_(True)).first():
            return
        if session.query(User).filter(User.username == username).first():
            print(f"[init_db] Admin not created: username '{username}' is already taken.")
            return
        session.add(User(username=username, password_hash=hash_password(password), is_admin=True))
        session.commit()
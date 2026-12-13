"""Systematic access tests for the browser pages.

    signed out      -> 303 redirect to /login (pages and form posts)
    admin           -> 403 on the tracking pages
    missing / wrong CSRF token on a form post -> 403, nothing is saved
"""
from __future__ import annotations

from datetime import date

import pytest

from services.weight_service import WeightService
from services.workout_service import WorkoutService
from tests.test_web_and_api_security import TODAY, alice, client, csrf_from, web_login  # noqa: F401

SIGNED_OUT_REDIRECT = [
    "/",
    "/workouts",
    "/workouts?week=1",
    "/workouts/new",
    "/workouts/1",
    "/workouts/1/edit",
    "/exercises",
    "/bodyweight",
]

ADMIN_FORBIDDEN = [
    "/workouts",
    "/workouts/new",
    "/workouts/1",
    "/workouts/1/edit",
    "/exercises",
    "/bodyweight",
]


# ------------------------------------------------------------------ signed out
@pytest.mark.parametrize("path", SIGNED_OUT_REDIRECT)
def test_signed_out_page_redirects_to_login(client, path):
    r = client.get(path, follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/login"


@pytest.mark.parametrize("path", ["/login", "/register"])
def test_login_and_register_are_open(client, path):
    assert client.get(path).status_code == 200


# ------------------------------------------------------------------ admin
@pytest.mark.parametrize("path", ADMIN_FORBIDDEN)
def test_admin_gets_403_on_tracking_pages(client, path):
    web_login(client, "admin", "admin123")
    assert client.get(path).status_code == 403


# ------------------------------------------------------------------ CSRF on every form post
@pytest.fixture()
def alices_records(client, alice):
    """Real records, so a delete/edit that slipped through would be visible."""
    workouts, weights = WorkoutService(), WeightService()
    workout_id = workouts.log_workout(alice["id"], date.today(), "original",
                                      [{"exercise_id": alice["exercise_id"], "sets": [{"weight_kg": 50, "reps": 5}]}])
    weights.add_entry(alice["id"], date.today(), 70.0)
    return {
        "workout_id": workout_id,
        "entry_id": weights.list_entries(alice["id"])[0]["id"],
        "unused_exercise_id": workouts.create_exercise(alice["id"], "Unused curl"),
    }


def form_posts(alice, records) -> list[tuple[str, dict]]:
    """Every form post a signed-in user can make, each with valid form data."""
    workout_form = {"workout_date": TODAY, "notes": "changed", "muscle_ids": ["1"],
                    "exercise_id": [str(alice["exercise_id"])], "weight_kg": ["60"], "reps": ["5"]}
    return [
        ("/workouts", workout_form),
        (f"/workouts/{records['workout_id']}/edit", workout_form),
        (f"/workouts/{records['workout_id']}/delete", {}),
        ("/exercises", {"name": "Sneaky exercise"}),
        (f"/exercises/{records['unused_exercise_id']}/delete", {}),
        ("/bodyweight/entries", {"entry_date": TODAY, "weight_kg": "99"}),
        ("/bodyweight/goal", {"goal_kg": "60"}),
        (f"/bodyweight/entries/{records['entry_id']}/delete", {}),
        ("/logout", {}),
    ]


FORM_POST_NAMES = ["create workout", "edit workout", "delete workout", "create exercise", "delete exercise",
                   "add bodyweight", "set goal", "delete bodyweight", "logout"]


def snapshot(user_id: int) -> dict:
    return {
        "workouts": WorkoutService().list_workouts(user_id),
        "exercises": WorkoutService().list_available_exercises(user_id),
        "bodyweight": WeightService().summary(user_id),
    }


@pytest.mark.parametrize("csrf", [None, "wrong-token"], ids=["missing token", "wrong token"])
@pytest.mark.parametrize("index", range(len(FORM_POST_NAMES)), ids=FORM_POST_NAMES)
def test_form_post_without_valid_csrf_is_rejected(client, alice, alices_records, index, csrf):
    path, data = form_posts(alice, alices_records)[index]
    web_login(client, "alice", "alice-pw")
    before = snapshot(alice["id"])

    if csrf is not None:
        data = {**data, "csrf": csrf}
    r = client.post(path, data=data, follow_redirects=False)

    assert r.status_code == 403
    assert snapshot(alice["id"]) == before  # nothing saved, changed or deleted
    assert client.get("/workouts", follow_redirects=False).status_code == 200  # still signed in (logout refused)


@pytest.mark.parametrize("index", range(len(FORM_POST_NAMES)), ids=FORM_POST_NAMES)
def test_signed_out_form_post_redirects_and_saves_nothing(client, alice, alices_records, index):
    path, data = form_posts(alice, alices_records)[index]
    before = snapshot(alice["id"])
    r = client.post(path, data=data, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"
    assert snapshot(alice["id"]) == before


# /login and /register answer a bad CSRF token with 400 and the form again
# (there is no signed-in user yet). What matters: nobody is signed in and no
# account is created.
def test_login_without_csrf_does_not_sign_in(client, alice):
    client.get("/login")
    r = client.post("/login", data={"username": "alice", "password": "alice-pw", "csrf": "wrong-token"},
                    follow_redirects=False)
    assert r.status_code == 400
    assert client.get("/workouts", follow_redirects=False).headers["location"] == "/login"


def test_register_without_csrf_creates_no_account(client):
    client.get("/register")
    r = client.post("/register", data={"username": "mallory", "password": "secret-pw",
                                       "password_repeat": "secret-pw"}, follow_redirects=False)
    assert r.status_code == 400
    login = web_login(client, "mallory", "secret-pw")
    assert login.status_code == 400  # account does not exist

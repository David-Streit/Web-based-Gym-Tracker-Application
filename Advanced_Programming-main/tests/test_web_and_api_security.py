"""End-to-end checks for the 'log a workout' workflow: web pages + REST API.

Covers allowed and denied operations:
  signed out -> redirect to /login (pages) / 401 (API)
  admin      -> 403 (no permission to log workouts)
  other user -> 404 (ownership: cannot read/edit/delete by changing the id)
  owner      -> 2xx
plus CSRF, PRG (303 redirects) and "errors keep inputs".
"""
from __future__ import annotations

import re
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from db import engine as db_engine
from db import session as db_session
from models.base import Base
from services.auth_service import AuthService
from services.workout_service import WorkoutService
from web.sessions import api_tokens, browser_sessions

TODAY = date.today().isoformat()


@pytest.fixture()
def client(monkeypatch):
    # One shared in-memory DB, usable from the TestClient's worker thread.
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool, future=True
    )
    import models.user  # noqa: F401  (registers all tables)
    Base.metadata.create_all(engine)
    monkeypatch.setattr(db_engine, "_ENGINE", engine)
    monkeypatch.setattr(db_session, "SessionLocal",
                        sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True))
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "admin123")
    browser_sessions.clear()
    api_tokens.clear()

    from api.main import app
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def alice():
    user_id = AuthService().register("alice", "alice-pw")
    exercise_id = WorkoutService().create_exercise(user_id, "Bench press")
    return {"id": user_id, "exercise_id": exercise_id}


@pytest.fixture()
def bob():
    user_id = AuthService().register("bob", "bob-pw")
    exercise_id = WorkoutService().create_exercise(user_id, "Squat")
    return {"id": user_id, "exercise_id": exercise_id}


def csrf_from(html: str) -> str:
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def web_login(client: TestClient, username: str, password: str):
    token = csrf_from(client.get("/login").text)
    return client.post("/login", data={"username": username, "password": password, "csrf": token},
                       follow_redirects=False)


def api_headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    r = client.post("/api/auth/token", data={"username": username, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def workout_body(exercise_id: int, day: str = TODAY) -> dict:
    return {"workout_date": day, "notes": "Push day",
            "entries": [{"exercise_id": exercise_id, "sets": [{"weight_kg": 70, "reps": 8},
                                                               {"weight_kg": 75, "reps": 6}]}]}


# ---------------------------------------------------------------- web pages
def test_signed_out_pages_redirect_to_login(client):
    for path in ("/workouts", "/workouts/new", "/exercises"):
        r = client.get(path, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/login"


def test_login_sets_httponly_session_cookie(client, alice):
    r = web_login(client, "alice", "alice-pw")
    assert r.status_code == 303
    cookie = r.headers["set-cookie"]
    assert "gym_session=" in cookie and "HttpOnly" in cookie and "samesite=lax" in cookie.lower()


def test_wrong_password_keeps_username(client, alice):
    r = web_login(client, "alice", "nope")
    assert r.status_code == 400
    assert "Invalid username or password" in r.text
    assert 'value="alice"' in r.text


def test_log_workout_end_to_end(client, alice):
    web_login(client, "alice", "alice-pw")
    form = client.get("/workouts/new")
    assert form.status_code == 200 and "Bench press" in form.text
    data = {"csrf": csrf_from(form.text), "workout_date": TODAY, "notes": "Felt strong",
            "muscle_ids": ["2"],
            "exercise_id": [str(alice["exercise_id"]), str(alice["exercise_id"]), ""],
            "weight_kg": ["70", "77,5", ""], "reps": ["8", "5", ""]}
    r = client.post("/workouts", data=data, follow_redirects=False)
    assert r.status_code == 303  # Post/Redirect/Get
    detail = client.get(r.headers["location"])
    assert "Workout saved." in detail.text
    assert "77.5 kg" in detail.text and "Bench press" in detail.text
    assert "Felt strong" in client.get("/workouts").text


def test_invalid_workout_keeps_inputs(client, alice):
    web_login(client, "alice", "alice-pw")
    token = csrf_from(client.get("/workouts/new").text)
    r = client.post("/workouts", data={"csrf": token, "workout_date": TODAY, "notes": "keep me",
                                       "exercise_id": [str(alice["exercise_id"])],
                                       "weight_kg": ["60"], "reps": ["0"]})
    assert r.status_code == 400
    assert "Reps must be" in r.text
    assert 'value="keep me"' in r.text and 'value="60"' in r.text


def test_post_without_csrf_token_is_rejected(client, alice):
    web_login(client, "alice", "alice-pw")
    r = client.post("/workouts", data={"workout_date": TODAY, "exercise_id": [str(alice["exercise_id"])],
                                       "weight_kg": ["60"], "reps": ["5"]})
    assert r.status_code == 403
    assert WorkoutService().list_workouts(alice["id"]) == []


def test_other_users_workout_is_not_reachable_by_id(client, alice, bob):
    bobs = WorkoutService().log_workout(bob["id"], date.today(), None,
                                        [{"exercise_id": bob["exercise_id"], "sets": [{"weight_kg": 100, "reps": 5}]}])
    web_login(client, "alice", "alice-pw")
    token = csrf_from(client.get("/workouts").text)
    assert client.get(f"/workouts/{bobs}").status_code == 404
    assert client.get(f"/workouts/{bobs}/edit").status_code == 404
    assert client.post(f"/workouts/{bobs}/delete", data={"csrf": token}).status_code == 404
    assert len(WorkoutService().list_workouts(bob["id"])) == 1  # unchanged


def test_cannot_log_sets_with_another_users_exercise(client, alice, bob):
    web_login(client, "alice", "alice-pw")
    token = csrf_from(client.get("/workouts/new").text)
    r = client.post("/workouts", data={"csrf": token, "workout_date": TODAY,
                                       "exercise_id": [str(bob["exercise_id"])],
                                       "weight_kg": ["60"], "reps": ["5"]})
    assert r.status_code == 400
    assert WorkoutService().list_workouts(alice["id"]) == []


def test_admin_gets_403_on_workout_pages(client):
    web_login(client, "admin", "admin123")
    assert client.get("/workouts").status_code == 403
    assert client.get("/workouts/new").status_code == 403


def test_logout_ends_session(client, alice):
    web_login(client, "alice", "alice-pw")
    token = csrf_from(client.get("/workouts").text)
    assert client.post("/logout", data={"csrf": token}, follow_redirects=False).status_code == 303
    assert client.get("/workouts", follow_redirects=False).headers["location"] == "/login"


# ---------------------------------------------------------------- REST API
def test_api_requires_token(client):
    assert client.get("/api/workouts").status_code == 401
    assert client.post("/api/workouts", json=workout_body(1)).status_code == 401


def test_api_admin_gets_403(client):
    headers = api_headers(client, "admin", "admin123")
    assert client.get("/api/workouts", headers=headers).status_code == 403


def test_api_crud_for_owner(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    r = client.post("/api/workouts", json=workout_body(alice["exercise_id"]), headers=h)
    assert r.status_code == 201
    workout = r.json()
    assert workout["set_count"] == 2 and workout["total_volume_kg"] == 70 * 8 + 75 * 6

    assert client.get(f"/api/workouts/{workout['id']}", headers=h).status_code == 200

    changed = workout_body(alice["exercise_id"], (date.today() - timedelta(days=1)).isoformat())
    changed["entries"][0]["sets"] = [{"weight_kg": 80, "reps": 3}]
    r = client.put(f"/api/workouts/{workout['id']}", json=changed, headers=h)
    assert r.status_code == 200 and r.json()["set_count"] == 1

    assert client.delete(f"/api/workouts/{workout['id']}", headers=h).status_code == 204
    assert client.get("/api/workouts", headers=h).json() == []


def test_api_ownership(client, alice, bob):
    bob_h = api_headers(client, "bob", "bob-pw")
    bobs = client.post("/api/workouts", json=workout_body(bob["exercise_id"]), headers=bob_h).json()["id"]
    alice_h = api_headers(client, "alice", "alice-pw")
    assert client.get(f"/api/workouts/{bobs}", headers=alice_h).status_code == 404
    assert client.put(f"/api/workouts/{bobs}", json=workout_body(alice["exercise_id"]),
                      headers=alice_h).status_code == 404
    assert client.delete(f"/api/workouts/{bobs}", headers=alice_h).status_code == 404
    assert client.get(f"/api/workouts/{bobs}", headers=bob_h).status_code == 200


def test_api_business_rules(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    future = (date.today() + timedelta(days=1)).isoformat()
    assert client.post("/api/workouts", json=workout_body(alice["exercise_id"], future), headers=h).status_code == 400
    assert client.post("/api/workouts", json=workout_body(alice["exercise_id"]), headers=h).status_code == 201
    dup = client.post("/api/workouts", json=workout_body(alice["exercise_id"]), headers=h)
    assert dup.status_code == 400 and "already" in dup.json()["detail"]
    bad = workout_body(alice["exercise_id"])
    bad["entries"][0]["sets"][0]["reps"] = 0
    assert client.post("/api/workouts", json=bad, headers=h).status_code == 422


def test_pages_and_api_share_the_same_data(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    client.post("/api/workouts", json=workout_body(alice["exercise_id"]), headers=h)
    web_login(client, "alice", "alice-pw")
    assert "Push day" in client.get("/workouts").text


# ---------------------------------------------------------------- optional fields, built-in exercises, week view
def builtin_id(user_id: int, name: str) -> int:
    return next(e["id"] for e in WorkoutService().list_available_exercises(user_id) if e["name"] == name)


def test_workout_with_only_muscle_groups(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    r = client.post("/api/workouts", json={"workout_date": TODAY, "muscle_ids": [1, 2]}, headers=h)
    assert r.status_code == 201 and r.json()["set_count"] == 0


def test_exercise_without_sets_or_weight(client, alice):
    web_login(client, "alice", "alice-pw")
    token = csrf_from(client.get("/workouts/new").text)
    r = client.post("/workouts", data={"csrf": token, "workout_date": TODAY,
                                       "exercise_id": [str(alice["exercise_id"]), str(alice["exercise_id"])],
                                       "weight_kg": ["", ""], "reps": ["", "12"]}, follow_redirects=False)
    assert r.status_code == 303
    workout = WorkoutService().list_workouts(alice["id"])[0]
    assert workout["entries"][0]["sets"] == [{"set_number": 1, "weight_kg": None, "reps": 12}]


def test_empty_workout_is_rejected(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    r = client.post("/api/workouts", json={"workout_date": TODAY}, headers=h)
    assert r.status_code == 400 and "at least one" in r.json()["detail"]


def test_builtin_exercises_available_and_hideable(client, alice, bob):
    bench = builtin_id(alice["id"], "Barbell Bench Press")
    web_login(client, "alice", "alice-pw")
    assert "Barbell Bench Press" in client.get("/workouts/new").text
    token = csrf_from(client.get("/exercises").text)
    assert client.post(f"/exercises/{bench}/delete", data={"csrf": token}, follow_redirects=False).status_code == 303
    assert "<span>Barbell Bench Press</span>" not in client.get("/exercises").text
    # Only hidden for alice, not for bob
    assert any(e["id"] == bench for e in WorkoutService().list_available_exercises(bob["id"]))
    # Bob cannot delete alice's custom exercise
    bob_h = api_headers(client, "bob", "bob-pw")
    assert client.delete(f"/api/exercises/{alice['exercise_id']}", headers=bob_h).status_code == 404


def test_heatmap_counts_muscles_per_week(client, alice):
    service = WorkoutService()
    squat = builtin_id(alice["id"], "Back Squat")  # muscle group: Legs
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    days = [monday + timedelta(days=i) for i in range(3) if monday + timedelta(days=i) <= today]
    # Legs ticked manually once, plus via the squat exercise on the other days
    service.log_workout(alice["id"], days[0], None, muscle_ids=[1, 2])
    for d in days[1:]:
        service.log_workout(alice["id"], d, None, entries=[{"exercise_id": squat, "sets": []}])
    levels = service.week_overview(alice["id"], 0)["levels"]
    assert levels["legs"] == min(len(days), 3)
    assert levels["chest"] == 1 and levels["back"] == 0

    web_login(client, "alice", "alice-pw")
    page = client.get("/workouts")
    assert "This week" in page.text and "heat-1" in page.text
    assert "Last week" in client.get("/workouts?week=1").text


# ---------------------------------------------------------------- bodyweight tracker
def test_bodyweight_page_flow(client, alice):
    web_login(client, "alice", "alice-pw")
    page = client.get("/bodyweight")
    assert page.status_code == 200 and "No entries yet" in page.text
    token = csrf_from(page.text)
    earlier = (date.today() - timedelta(days=7)).isoformat()
    assert client.post("/bodyweight/entries", data={"csrf": token, "entry_date": earlier, "weight_kg": "85"},
                       follow_redirects=False).status_code == 303
    client.post("/bodyweight/entries", data={"csrf": token, "entry_date": TODAY, "weight_kg": "82,5"})
    client.post("/bodyweight/goal", data={"csrf": token, "goal_kg": "80"})
    page = client.get("/bodyweight").text
    assert "82.5 kg" in page and "Lose 2.5 kg" in page and "50%" in page

    bad = client.post("/bodyweight/entries", data={"csrf": token, "entry_date": TODAY, "weight_kg": "-3"})
    assert bad.status_code == 400 and 'value="-3"' in bad.text


def test_bodyweight_api_and_ownership(client, alice, bob):
    alice_h = api_headers(client, "alice", "alice-pw")
    r = client.post("/api/bodyweight/entries", json={"entry_date": TODAY, "weight_kg": 70.2}, headers=alice_h)
    assert r.status_code == 201
    entry_id = r.json()["id"]
    assert client.put("/api/bodyweight/goal", json={"goal_kg": 72}, headers=alice_h).json()["remaining"] == "Gain 1.8 kg"

    bob_h = api_headers(client, "bob", "bob-pw")
    assert client.get(f"/api/bodyweight/entries/{entry_id}", headers=bob_h).status_code == 404
    assert client.delete(f"/api/bodyweight/entries/{entry_id}", headers=bob_h).status_code == 404
    assert client.get("/api/bodyweight").status_code == 401
    admin_h = api_headers(client, "admin", "admin123")
    assert client.get("/api/bodyweight", headers=admin_h).status_code == 403
    assert client.delete(f"/api/bodyweight/entries/{entry_id}", headers=alice_h).status_code == 204


def test_admin_cannot_open_bodyweight_page(client):
    web_login(client, "admin", "admin123")
    assert client.get("/bodyweight").status_code == 403


def test_form_has_15_exercise_rows_with_sets_field(client, alice):
    web_login(client, "alice", "alice-pw")
    form = client.get("/workouts/new").text
    assert form.count('name="exercise_id"') == 15
    assert form.count('name="sets"') == 15
    assert 'data-muscle="' in form  # used to tick the exercise's muscle group


def test_sets_field_repeats_the_row(client, alice):
    web_login(client, "alice", "alice-pw")
    token = csrf_from(client.get("/workouts/new").text)
    ex = str(alice["exercise_id"])
    r = client.post("/workouts", data={"csrf": token, "workout_date": TODAY,
                                       "exercise_id": [ex, ex, ""], "sets": ["3", "", ""],
                                       "weight_kg": ["60", "70", ""], "reps": ["8", "5", ""]},
                    follow_redirects=False)
    assert r.status_code == 303
    sets = WorkoutService().list_workouts(alice["id"])[0]["entries"][0]["sets"]
    assert [(s["weight_kg"], s["reps"]) for s in sets] == [(60, 8), (60, 8), (60, 8), (70, 5)]
    # The edit form groups identical sets into one row again.
    edit = client.get(r.headers["location"] + "/edit").text
    assert 'value="3"' in edit and edit.count('name="exercise_id"') == 15


def test_invalid_set_count_keeps_inputs(client, alice):
    web_login(client, "alice", "alice-pw")
    token = csrf_from(client.get("/workouts/new").text)
    r = client.post("/workouts", data={"csrf": token, "workout_date": TODAY, "notes": "keep me",
                                       "exercise_id": [str(alice["exercise_id"])], "sets": ["0"],
                                       "weight_kg": ["60"], "reps": ["5"]})
    assert r.status_code == 400
    assert "sets must be between 1 and 20" in r.text and 'value="keep me"' in r.text
    assert WorkoutService().list_workouts(alice["id"]) == []


def test_sets_weight_or_reps_need_an_exercise(client, alice):
    web_login(client, "alice", "alice-pw")
    token = csrf_from(client.get("/workouts/new").text)
    for field, value in (("sets", "3"), ("weight_kg", "60"), ("reps", "8")):
        data = {"csrf": token, "workout_date": TODAY, "muscle_ids": ["2"],
                "exercise_id": [""], "sets": [""], "weight_kg": [""], "reps": [""]}
        data[field] = [value]
        r = client.post("/workouts", data=data)
        assert r.status_code == 400 and "Row 1: choose an exercise." in r.text
    assert WorkoutService().list_workouts(alice["id"]) == []


def test_muscle_groups_alone_can_be_saved(client, alice):
    web_login(client, "alice", "alice-pw")
    token = csrf_from(client.get("/workouts/new").text)
    r = client.post("/workouts", data={"csrf": token, "workout_date": TODAY, "muscle_ids": ["2", "3"],
                                       "exercise_id": [""] * 15, "sets": [""] * 15,
                                       "weight_kg": [""] * 15, "reps": [""] * 15},
                    follow_redirects=False)
    assert r.status_code == 303
    workout = WorkoutService().list_workouts(alice["id"])[0]
    assert workout["entries"] == [] and workout["muscle_ids"] == [2, 3]

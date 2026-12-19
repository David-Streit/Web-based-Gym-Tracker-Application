"""Systematic access and error tests for every REST endpoint.

The endpoint lists below are the single source of truth. Each test runs once
per row (pytest.mark.parametrize), so a failure names the exact endpoint.
test_every_api_route_is_listed() fails when someone adds an endpoint and
forgets to put it here, so a new endpoint can never skip these checks.

    no / invalid token          -> 401
    admin on personal data      -> 403
    normal user on admin routes -> 403
    another user's id / unknown -> 404 (we never reveal that it exists)
    wrong types, missing fields -> 422 (Pydantic, before the route runs)
    broken business rule        -> 400 (ValidationError from the service)
"""
from __future__ import annotations

import re
from datetime import date, timedelta

import pytest

from tests.test_web_and_api_security import (  # noqa: F401  (fixtures are used by name)
    TODAY,
    alice,
    api_headers,
    bob,
    client,
    workout_body,
)

YESTERDAY = (date.today() - timedelta(days=1)).isoformat()
TOMORROW = (date.today() + timedelta(days=1)).isoformat()
MISSING_ID = 999999

# ------------------------------------------------------------------ endpoint lists
# Paths are written exactly like in the route decorators, so they can be
# compared with app.routes. {..._id} is filled in by url() below.
PUBLIC = [
    ("POST", "/api/auth/token"),
    ("GET", "/api/health"),
]

# Personal data: 401 without token, 403 for admin.
USER_ONLY = [
    ("GET", "/api/workouts"),
    ("POST", "/api/workouts"),
    ("GET", "/api/workouts/{workout_id}"),
    ("PUT", "/api/workouts/{workout_id}"),
    ("DELETE", "/api/workouts/{workout_id}"),
    ("GET", "/api/exercises"),
    ("POST", "/api/exercises"),
    ("DELETE", "/api/exercises/{exercise_id}"),
    ("GET", "/api/bodyweight"),
    ("POST", "/api/bodyweight/entries"),
    ("GET", "/api/bodyweight/entries/{entry_id}"),
    ("PUT", "/api/bodyweight/entries/{entry_id}"),
    ("DELETE", "/api/bodyweight/entries/{entry_id}"),
    ("PUT", "/api/bodyweight/goal"),
    ("GET", "/api/prs"),
    ("GET", "/api/prs/best"),
    ("POST", "/api/prs"),
    ("GET", "/api/prs/{pr_id}"),
    ("PUT", "/api/prs/{pr_id}"),
    ("DELETE", "/api/prs/{pr_id}"),
    ("GET", "/api/overview/week"),
]

# Reference data: 401 without token, but admins may read it.
ANY_ACCOUNT = [
    ("GET", "/api/muscles"),
]

# Admin area: 401 without token, 403 for normal users (tests/test_admin_area.py covers 2xx/404).
ADMIN_ONLY = [
    ("GET", "/api/admin/users"),
    ("DELETE", "/api/admin/users/{username}/workouts/{workout_id}"),
]

PROTECTED = USER_ONLY + ANY_ACCOUNT + ADMIN_ONLY

# A valid body for every endpoint that needs one, so a 401/403 can only come
# from the auth check and not from a broken request.
BODIES = {
    ("POST", "/api/workouts"): {"workout_date": TODAY, "muscle_ids": [1]},
    ("PUT", "/api/workouts/{workout_id}"): {"workout_date": TODAY, "muscle_ids": [1]},
    ("POST", "/api/exercises"): {"name": "Test exercise"},
    ("POST", "/api/bodyweight/entries"): {"entry_date": TODAY, "weight_kg": 80},
    ("PUT", "/api/bodyweight/entries/{entry_id}"): {"entry_date": TODAY, "weight_kg": 80},
    ("PUT", "/api/bodyweight/goal"): {"goal_kg": 75},
    ("POST", "/api/prs"): {"exercise": "Bench press", "weight_kg": 80, "recorded_date": TODAY},
    ("PUT", "/api/prs/{pr_id}"): {"weight_kg": 80, "recorded_date": TODAY},
}


def url(path: str, record_id: int = 1) -> str:
    """'/api/workouts/{workout_id}' -> '/api/workouts/1'."""
    return re.sub(r"\{\w+\}", str(record_id), path)


def call(client, method: str, path: str, headers: dict | None = None, record_id: int = 1, body=None):
    return client.request(method, url(path, record_id), json=body or BODIES.get((method, path)), headers=headers)


def names(endpoints) -> list[str]:
    """Readable test names, e.g. test_401_without_token[GET /api/workouts]."""
    return [f"{row[0]} {row[1]}" for row in endpoints]


# ------------------------------------------------------------------ the lists are complete
def test_every_api_route_is_listed(client):
    """Compares our lists with the endpoints FastAPI documents in /docs (the OpenAPI schema)."""
    from api.main import app

    registered = {
        (method.upper(), path)
        for path, operations in app.openapi()["paths"].items()
        if path.startswith("/api")
        for method in operations
    }
    listed = set(PUBLIC + PROTECTED)
    not_listed = registered - listed
    not_registered = listed - registered
    assert not not_listed, f"New endpoint(s), add them to the lists in tests/test_api_access.py: {sorted(not_listed)}"
    assert not not_registered, f"Listed endpoint(s) do not exist (renamed or removed?): {sorted(not_registered)}"


def _documented(method: str, path: str) -> set[str]:
    from api.main import app
    return set(app.openapi()["paths"][path][method.lower()]["responses"])


@pytest.mark.parametrize("method,path", PROTECTED, ids=names(PROTECTED))
def test_openapi_documents_401(method, path):
    """The contract in /docs lists the errors the code really returns."""
    assert "401" in _documented(method, path)


@pytest.mark.parametrize("method,path", USER_ONLY + ADMIN_ONLY, ids=names(USER_ONLY + ADMIN_ONLY))
def test_openapi_documents_403(method, path):
    assert "403" in _documented(method, path)


# ------------------------------------------------------------------ 401: not signed in
@pytest.mark.parametrize("method,path", PROTECTED, ids=names(PROTECTED))
def test_401_without_token(client, method, path):
    r = call(client, method, path)
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("method,path", PROTECTED, ids=names(PROTECTED))
def test_401_with_made_up_token(client, method, path):
    r = call(client, method, path, headers={"Authorization": "Bearer nonsense"})
    assert r.status_code == 401


def test_401_with_wrong_password(client, alice):
    r = client.post("/api/auth/token", data={"username": "alice", "password": "wrong"})
    assert r.status_code == 401


# ------------------------------------------------------------------ 403: admin
@pytest.mark.parametrize("method,path", USER_ONLY, ids=names(USER_ONLY))
def test_403_for_admin(client, method, path):
    admin = api_headers(client, "admin", "admin123")
    assert call(client, method, path, headers=admin).status_code == 403


@pytest.mark.parametrize("method,path", ADMIN_ONLY, ids=names(ADMIN_ONLY))
def test_403_for_normal_user_on_admin_routes(client, alice, method, path):
    h = api_headers(client, "alice", "alice-pw")
    assert call(client, method, path, headers=h).status_code == 403


def test_admin_may_read_muscles(client):
    admin = api_headers(client, "admin", "admin123")
    assert client.get("/api/muscles", headers=admin).status_code == 200


# ------------------------------------------------------------------ 404: other user's data / unknown id
@pytest.fixture()
def alices_data(client, alice):
    """Alice has one workout, one bodyweight entry and one own exercise."""
    h = api_headers(client, "alice", "alice-pw")
    workout = client.post("/api/workouts", json=workout_body(alice["exercise_id"]), headers=h)
    entry = client.post("/api/bodyweight/entries", json={"entry_date": TODAY, "weight_kg": 70}, headers=h)
    assert workout.status_code == 201 and entry.status_code == 201
    return {
        "headers": h,
        "workout_id": workout.json()["id"],
        "entry_id": entry.json()["id"],
        "exercise_id": alice["exercise_id"],
    }


# Every endpoint that takes an id: (method, path, which of alice's ids to use, body)
BY_ID = [
    ("GET", "/api/workouts/{workout_id}", "workout_id", None),
    ("PUT", "/api/workouts/{workout_id}", "workout_id", {"workout_date": YESTERDAY, "muscle_ids": [1]}),
    ("DELETE", "/api/workouts/{workout_id}", "workout_id", None),
    ("GET", "/api/bodyweight/entries/{entry_id}", "entry_id", None),
    ("PUT", "/api/bodyweight/entries/{entry_id}", "entry_id", {"entry_date": YESTERDAY, "weight_kg": 99}),
    ("DELETE", "/api/bodyweight/entries/{entry_id}", "entry_id", None),
    ("DELETE", "/api/exercises/{exercise_id}", "exercise_id", None),
]


@pytest.mark.parametrize("row", BY_ID, ids=names(BY_ID))
def test_openapi_documents_404(row):
    method, path, _, _ = row
    assert "404" in _documented(method, path)


def alices_snapshot(client, h) -> dict:
    return {
        "workouts": client.get("/api/workouts", headers=h).json(),
        "bodyweight": client.get("/api/bodyweight", headers=h).json(),
        "exercises": client.get("/api/exercises", headers=h).json(),
    }


@pytest.mark.parametrize("row", BY_ID, ids=names(BY_ID))
def test_404_for_another_users_record(client, alices_data, bob, row):
    method, path, id_key, body = row
    before = alices_snapshot(client, alices_data["headers"])

    bob_h = api_headers(client, "bob", "bob-pw")
    r = call(client, method, path, headers=bob_h, record_id=alices_data[id_key], body=body)

    assert r.status_code == 404
    assert alices_snapshot(client, alices_data["headers"]) == before  # nothing changed


@pytest.mark.parametrize("row", BY_ID, ids=names(BY_ID))
def test_404_for_unknown_id(client, alices_data, row):
    method, path, _, body = row
    r = call(client, method, path, headers=alices_data["headers"], record_id=MISSING_ID, body=body)
    assert r.status_code == 404


def test_other_users_record_and_unknown_id_look_the_same(client, alices_data, bob):
    """Same status and message, so bob cannot find out which ids exist."""
    bob_h = api_headers(client, "bob", "bob-pw")
    foreign = client.get(f"/api/workouts/{alices_data['workout_id']}", headers=bob_h)
    missing = client.get(f"/api/workouts/{MISSING_ID}", headers=bob_h)
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json()


# ------------------------------------------------------------------ 422: invalid input
INVALID_INPUT = {
    "workout: missing workout_date": ("POST", "/api/workouts", {"notes": "no date", "muscle_ids": [1]}),
    "workout: date is not a date": ("POST", "/api/workouts", {"workout_date": "not-a-date", "muscle_ids": [1]}),
    "workout: muscle_ids not a list": ("POST", "/api/workouts", {"workout_date": TODAY, "muscle_ids": "legs"}),
    "workout: reps 0": ("POST", "/api/workouts", {
        "workout_date": TODAY, "entries": [{"exercise_id": 1, "sets": [{"reps": 0}]}]}),
    "workout: negative weight": ("POST", "/api/workouts", {
        "workout_date": TODAY, "entries": [{"exercise_id": 1, "sets": [{"weight_kg": -5}]}]}),
    "workout: id not a number": ("GET", "/api/workouts/abc", None),
    "exercise: missing name": ("POST", "/api/exercises", {}),
    "exercise: empty name": ("POST", "/api/exercises", {"name": ""}),
    "bodyweight: weight_kg abc": ("POST", "/api/bodyweight/entries", {"entry_date": TODAY, "weight_kg": "abc"}),
    "bodyweight: missing entry_date": ("POST", "/api/bodyweight/entries", {"weight_kg": 80}),
    "bodyweight: weight 0": ("POST", "/api/bodyweight/entries", {"entry_date": TODAY, "weight_kg": 0}),
    "goal: negative": ("PUT", "/api/bodyweight/goal", {"goal_kg": -1}),
    "overview: offset abc": ("GET", "/api/overview/week?offset=abc", None),
}


@pytest.mark.parametrize("method,path,body", list(INVALID_INPUT.values()), ids=list(INVALID_INPUT))
def test_422_invalid_input(client, alice, method, path, body):
    h = api_headers(client, "alice", "alice-pw")
    r = client.request(method, path, json=body, headers=h)
    assert r.status_code == 422
    assert client.get("/api/workouts", headers=h).json() == []  # nothing was saved


# ------------------------------------------------------------------ 400: business rules
def test_400_workout_in_the_future(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    r = client.post("/api/workouts", json=workout_body(alice["exercise_id"], TOMORROW), headers=h)
    assert r.status_code == 400
    assert client.get("/api/workouts", headers=h).json() == []


def test_400_second_workout_on_the_same_day(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    assert client.post("/api/workouts", json=workout_body(alice["exercise_id"]), headers=h).status_code == 201
    r = client.post("/api/workouts", json=workout_body(alice["exercise_id"]), headers=h)
    assert r.status_code == 400
    assert len(client.get("/api/workouts", headers=h).json()) == 1


def test_400_delete_own_exercise_used_in_a_workout(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    client.post("/api/workouts", json=workout_body(alice["exercise_id"]), headers=h)
    r = client.delete(f"/api/exercises/{alice['exercise_id']}", headers=h)
    assert r.status_code == 400
    assert any(e["id"] == alice["exercise_id"] for e in client.get("/api/exercises", headers=h).json())


def test_400_bodyweight_entry_in_the_future(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    r = client.post("/api/bodyweight/entries", json={"entry_date": TOMORROW, "weight_kg": 80}, headers=h)
    assert r.status_code == 400


def test_400_negative_week_offset(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    r = client.get("/api/overview/week?offset=-1", headers=h)
    assert r.status_code == 400
    assert "Future weeks" in r.json()["detail"]


# ------------------------------------------------------------------ new endpoints: muscles + week overview
def test_muscles_lists_the_seven_seeded_groups(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    r = client.get("/api/muscles", headers=h)
    assert r.status_code == 200
    assert [m["svg_key"] for m in r.json()] == ["legs", "chest", "back", "shoulders", "biceps", "triceps", "abs"]
    assert set(r.json()[0]) == {"id", "name", "svg_key"}


def muscle_id(client, h, svg_key: str) -> int:
    return next(m["id"] for m in client.get("/api/muscles", headers=h).json() if m["svg_key"] == svg_key)


def muscle(overview: dict, svg_key: str) -> dict:
    return next(m for m in overview["muscles"] if m["svg_key"] == svg_key)


def test_week_overview_counts_and_levels(client, alice):
    """Uses last week (offset=1), so the test works on every weekday, also on a Monday."""
    h = api_headers(client, "alice", "alice-pw")
    legs, chest = muscle_id(client, h, "legs"), muscle_id(client, h, "chest")
    this_monday = date.today() - timedelta(days=date.today().weekday())
    last_monday = this_monday - timedelta(days=7)

    for day in (last_monday, last_monday + timedelta(days=2)):  # legs twice last week
        r = client.post("/api/workouts", json={"workout_date": day.isoformat(), "muscle_ids": [legs]}, headers=h)
        assert r.status_code == 201
    client.post("/api/workouts", json={"workout_date": TODAY, "muscle_ids": [chest]}, headers=h)  # this week

    last_week = client.get("/api/overview/week?offset=1", headers=h).json()
    assert last_week["week_offset"] == 1
    assert last_week["week_start"] == last_monday.isoformat()
    assert last_week["week_end"] == (last_monday + timedelta(days=6)).isoformat()
    assert muscle(last_week, "legs")["count"] == 2 and muscle(last_week, "legs")["level"] == 2
    assert muscle(last_week, "chest")["count"] == 0 and muscle(last_week, "chest")["level"] == 0
    # offset=1 does not include this week's workout
    assert TODAY not in [w["workout_date"] for w in last_week["workouts"]]
    assert [w["workout_date"] for w in last_week["workouts"]] == [
        last_monday.isoformat(), (last_monday + timedelta(days=2)).isoformat()]  # Monday first

    this_week = client.get("/api/overview/week", headers=h).json()  # offset defaults to 0
    assert [w["workout_date"] for w in this_week["workouts"]] == [TODAY]
    assert muscle(this_week, "chest")["level"] == 1 and muscle(this_week, "legs")["level"] == 0


def test_week_overview_level_stops_at_three(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    legs = muscle_id(client, h, "legs")
    last_monday = date.today() - timedelta(days=date.today().weekday() + 7)
    for i in range(4):
        day = (last_monday + timedelta(days=i)).isoformat()
        client.post("/api/workouts", json={"workout_date": day, "muscle_ids": [legs]}, headers=h)

    legs_row = muscle(client.get("/api/overview/week?offset=1", headers=h).json(), "legs")
    assert legs_row["count"] == 4 and legs_row["level"] == 3


def test_week_overview_only_shows_own_workouts(client, alice, bob):
    bob_h = api_headers(client, "bob", "bob-pw")
    client.post("/api/workouts", json={"workout_date": TODAY, "muscle_ids": [1]}, headers=bob_h)
    alice_h = api_headers(client, "alice", "alice-pw")
    overview = client.get("/api/overview/week", headers=alice_h).json()
    assert overview["workouts"] == []
    assert all(m["count"] == 0 for m in overview["muscles"])

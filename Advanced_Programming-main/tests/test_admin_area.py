"""Admin area: browser pages (/admin) and REST API (/api/admin).

    signed out          -> 303 to /login (pages) / 401 (API)
    normal user         -> 403 (role check before AdminService is called)
    admin               -> 2xx
    unknown user / admin account / entry of another user -> 404
    missing CSRF token  -> 403, nothing is deleted
"""
from __future__ import annotations

from datetime import date

import pytest

from services.weight_service import WeightService
from services.workout_service import WorkoutService
from tests.test_web_and_api_security import (  # noqa: F401
    alice,
    api_headers,
    bob,
    client,
    csrf_from,
    web_login,
)

DAY = date(2026, 5, 1)


@pytest.fixture()
def alice_data(alice):
    ws = WorkoutService()
    workout_id = ws.log_workout(alice["id"], DAY, "Push day",
                                [{"exercise_id": alice["exercise_id"], "sets": [{"weight_kg": 70, "reps": 8}]}])
    pr_id = ws.save_pr(alice["id"], "Bench press", 80.0, DAY)
    WeightService().add_entry(alice["id"], DAY, 70.5)
    entry_id = WeightService().list_entries(alice["id"])[0]["id"]
    custom_id = ws.create_exercise(alice["id"], "Cable fly")
    return {**alice, "workout_id": workout_id, "pr_id": pr_id, "entry_id": entry_id, "custom_id": custom_id}


def admin_client(client):
    web_login(client, "admin", "admin123")
    return csrf_from(client.get("/admin").text)


# ------------------------------------------------------------------ access
@pytest.mark.parametrize("path", ["/admin", "/admin/users/alice"])
def test_signed_out_redirects_to_login(client, path):
    r = client.get(path, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"


@pytest.mark.parametrize("path", ["/admin", "/admin?q=a", "/admin/users/alice"])
def test_normal_user_gets_403(client, alice, path):
    web_login(client, "alice", "alice-pw")
    assert client.get(path).status_code == 403


def test_normal_user_cannot_post_admin_forms(client, alice_data):
    web_login(client, "alice", "alice-pw")
    token = csrf_from(client.get("/workouts").text)
    r = client.post(f"/admin/users/alice/workouts/{alice_data['workout_id']}/delete", data={"csrf": token})
    assert r.status_code == 403
    WorkoutService().get_workout(alice_data["workout_id"], alice_data["id"])  # still there


def test_normal_user_has_no_admin_link(client, alice):
    web_login(client, "alice", "alice-pw")
    assert 'href="/admin"' not in client.get("/workouts").text


# ------------------------------------------------------------------ admin pages
def test_admin_home_redirects_to_admin_area(client):
    web_login(client, "admin", "admin123")
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/admin"


def test_admin_lists_and_searches_normal_users(client, alice, bob):
    web_login(client, "admin", "admin123")
    page = client.get("/admin").text
    assert 'href="/admin"' in page  # nav link
    assert "alice" in page and "bob" in page
    assert "/admin/users/admin" not in page  # admins are never listed
    filtered = client.get("/admin?q=ALI").text
    assert "/admin/users/alice" in filtered and "/admin/users/bob" not in filtered


def test_admin_sees_entries_of_user(client, alice_data):
    web_login(client, "admin", "admin123")
    page = client.get("/admin/users/alice").text
    for text in ("01.05.2026", "Push day", "Bench press", "80 kg", "70.5 kg", "Cable fly"):
        assert text in page


@pytest.mark.parametrize("username", ["nobody", "admin"])
def test_unknown_user_or_admin_account_is_404(client, username):
    web_login(client, "admin", "admin123")
    assert client.get(f"/admin/users/{username}").status_code == 404


@pytest.mark.parametrize("kind,key,check", [
    ("workouts", "workout_id", lambda d: WorkoutService().list_workouts(d["id"]) == []),
    ("prs", "pr_id", lambda d: WorkoutService().list_prs(d["id"]) == []),
    ("bodyweight", "entry_id", lambda d: WeightService().list_entries(d["id"]) == []),
    ("exercises", "custom_id", lambda d: "Cable fly" not in [e["name"] for e in WorkoutService().list_exercises(d["id"])]),
])
def test_admin_deletes_entry(client, alice_data, kind, key, check):
    token = admin_client(client)
    r = client.post(f"/admin/users/alice/{kind}/{alice_data[key]}/delete", data={"csrf": token},
                    follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/admin/users/alice"
    assert check(alice_data)
    assert "deleted" in client.get("/admin/users/alice").text  # flash message


def test_admin_delete_without_csrf_is_403(client, alice_data):
    admin_client(client)
    r = client.post(f"/admin/users/alice/workouts/{alice_data['workout_id']}/delete", data={"csrf": "wrong"})
    assert r.status_code == 403
    assert len(WorkoutService().list_workouts(alice_data["id"])) == 1


def test_admin_cannot_delete_entry_through_other_user(client, alice_data, bob):
    """Bob's URL with Alice's workout id: ownership still applies -> 404."""
    token = admin_client(client)
    r = client.post(f"/admin/users/bob/workouts/{alice_data['workout_id']}/delete", data={"csrf": token})
    assert r.status_code == 404
    assert len(WorkoutService().list_workouts(alice_data["id"])) == 1


def test_admin_sets_weight_goal(client, alice):
    token = admin_client(client)
    r = client.post("/admin/users/alice/goal", data={"goal_kg": "68,5", "csrf": token}, follow_redirects=False)
    assert r.status_code == 303
    assert WeightService().get_goal(alice["id"]) == 68.5


def test_admin_invalid_goal_keeps_input(client, alice):
    token = admin_client(client)
    r = client.post("/admin/users/alice/goal", data={"goal_kg": "abc", "csrf": token})
    assert r.status_code == 400
    assert 'value="abc"' in r.text
    assert WeightService().get_goal(alice["id"]) is None


# ------------------------------------------------------------------ admin API
def test_api_admin_users_requires_token(client):
    assert client.get("/api/admin/users").status_code == 401


def test_api_admin_users_forbidden_for_normal_user(client, alice):
    headers = api_headers(client, "alice", "alice-pw")
    assert client.get("/api/admin/users", headers=headers).status_code == 403


def test_api_admin_lists_users(client, alice_data, bob):
    headers = api_headers(client, "admin", "admin123")
    r = client.get("/api/admin/users", headers=headers)
    assert r.status_code == 200
    assert {u["username"]: u["workout_count"] for u in r.json()} == {"alice": 1, "bob": 0}
    assert [u["username"] for u in client.get("/api/admin/users?q=bo", headers=headers).json()] == ["bob"]


def test_api_admin_delete_workout(client, alice_data, bob):
    url = f"/api/admin/users/alice/workouts/{alice_data['workout_id']}"
    assert client.delete(url).status_code == 401
    assert client.delete(url, headers=api_headers(client, "alice", "alice-pw")).status_code == 403
    admin = api_headers(client, "admin", "admin123")
    other = f"/api/admin/users/bob/workouts/{alice_data['workout_id']}"
    assert client.delete(other, headers=admin).status_code == 404
    assert client.delete("/api/admin/users/nobody/workouts/1", headers=admin).status_code == 404
    assert client.delete(url, headers=admin).status_code == 204
    assert client.delete(url, headers=admin).status_code == 404

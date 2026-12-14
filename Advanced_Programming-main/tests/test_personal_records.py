"""Personal records (PR) tracker: web page /prs, REST API /api/prs and the service.

Same checks as the bodyweight tests:
  signed out -> redirect to /login (web) / 401 (API)
  admin      -> 403
  other user -> 404 (and the PR is unchanged)
  owner      -> 2xx
plus CSRF, PRG (303) and "errors keep the inputs".
"""
from __future__ import annotations

from datetime import date, timedelta

from services.auth_service import AuthService
from services.workout_service import WorkoutService
from tests.test_web_and_api_security import (  # noqa: F401  (fixtures are used by name)
    TODAY, alice, api_headers, bob, client, csrf_from, web_login,
)

TOMORROW = (date.today() + timedelta(days=1)).isoformat()
LAST_WEEK = (date.today() - timedelta(days=7)).isoformat()


# ---------------------------------------------------------------- web page
def test_prs_page_requires_login(client):
    r = client.get("/prs", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"


def test_add_pr_on_page(client, alice):
    web_login(client, "alice", "alice-pw")
    page = client.get("/prs")
    assert page.status_code == 200 and "No PRs yet" in page.text
    token = csrf_from(page.text)

    r = client.post("/prs", data={"csrf": token, "exercise": "Bench press", "weight_kg": "82,5",
                                  "recorded_date": TODAY}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/prs"
    page = client.get("/prs").text
    assert "PR saved." in page and "Bench press" in page and "82.5 kg" in page


def test_invalid_weight_keeps_inputs(client, alice):
    web_login(client, "alice", "alice-pw")
    token = csrf_from(client.get("/prs").text)
    r = client.post("/prs", data={"csrf": token, "exercise": "Bench press", "weight_kg": "-5",
                                  "recorded_date": LAST_WEEK})
    assert r.status_code == 400
    assert 'value="-5"' in r.text and f'value="{LAST_WEEK}"' in r.text
    assert 'value="Bench press" selected' in r.text
    assert WorkoutService().list_prs(alice["id"]) == []


def test_post_without_csrf_is_rejected(client, alice):
    web_login(client, "alice", "alice-pw")
    r = client.post("/prs", data={"exercise": "Bench press", "weight_kg": "80", "recorded_date": TODAY})
    assert r.status_code == 403
    assert WorkoutService().list_prs(alice["id"]) == []


def test_admin_cannot_open_prs_page(client):
    web_login(client, "admin", "admin123")
    assert client.get("/prs").status_code == 403


def test_edit_and_delete_on_page(client, alice):
    pr_id = WorkoutService().save_pr(alice["id"], "Bench press", 80, date.today())
    web_login(client, "alice", "alice-pw")
    token = csrf_from(client.get(f"/prs/{pr_id}/edit").text)

    bad = client.post(f"/prs/{pr_id}/edit", data={"csrf": token, "weight_kg": "abc", "recorded_date": TODAY})
    assert bad.status_code == 400 and 'value="abc"' in bad.text

    r = client.post(f"/prs/{pr_id}/edit", data={"csrf": token, "weight_kg": "85", "recorded_date": LAST_WEEK},
                    follow_redirects=False)
    assert r.status_code == 303
    assert WorkoutService().get_pr_by_id(pr_id, alice["id"])["weight_kg"] == 85

    r = client.post(f"/prs/{pr_id}/delete", data={"csrf": token}, follow_redirects=False)
    assert r.status_code == 303
    assert "PR deleted." in client.get("/prs").text
    assert WorkoutService().list_prs(alice["id"]) == []


def test_other_users_pr_is_404_on_page(client, alice, bob):
    pr_id = WorkoutService().save_pr(alice["id"], "Bench press", 80, date.today())
    web_login(client, "bob", "bob-pw")
    token = csrf_from(client.get("/prs").text)
    assert client.get(f"/prs/{pr_id}/edit").status_code == 404
    assert client.post(f"/prs/{pr_id}/edit",
                       data={"csrf": token, "weight_kg": "1", "recorded_date": TODAY}).status_code == 404
    assert client.post(f"/prs/{pr_id}/delete", data={"csrf": token}).status_code == 404
    assert WorkoutService().get_pr_by_id(pr_id, alice["id"])["weight_kg"] == 80


# ---------------------------------------------------------------- REST API
def test_api_requires_token_and_blocks_admin(client):
    assert client.get("/api/prs").status_code == 401
    admin_h = api_headers(client, "admin", "admin123")
    assert client.get("/api/prs", headers=admin_h).status_code == 403
    assert client.get("/api/prs/best", headers=admin_h).status_code == 403


def test_api_crud_for_owner(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    r = client.post("/api/prs", json={"exercise": "Bench press", "weight_kg": 80, "recorded_date": LAST_WEEK},
                    headers=h)
    assert r.status_code == 201
    pr = r.json()
    assert pr["exercise"] == "Bench press" and pr["weight_kg"] == 80

    assert client.get(f"/api/prs/{pr['id']}", headers=h).status_code == 200
    r = client.put(f"/api/prs/{pr['id']}", json={"weight_kg": 82.5, "recorded_date": TODAY}, headers=h)
    assert r.status_code == 200 and r.json()["weight_kg"] == 82.5 and r.json()["date"] == TODAY
    assert [p["id"] for p in client.get("/api/prs", headers=h).json()] == [pr["id"]]
    assert client.get("/api/prs/best", headers=h).json()[0]["weight_kg"] == 82.5

    assert client.delete(f"/api/prs/{pr['id']}", headers=h).status_code == 204
    assert client.get(f"/api/prs/{pr['id']}", headers=h).status_code == 404


def test_api_other_user_gets_404(client, alice, bob):
    pr_id = WorkoutService().save_pr(alice["id"], "Bench press", 80, date.today())
    bob_h = api_headers(client, "bob", "bob-pw")
    assert client.get(f"/api/prs/{pr_id}", headers=bob_h).status_code == 404
    assert client.put(f"/api/prs/{pr_id}", json={"weight_kg": 1, "recorded_date": TODAY},
                      headers=bob_h).status_code == 404
    assert client.delete(f"/api/prs/{pr_id}", headers=bob_h).status_code == 404
    assert client.get("/api/prs", headers=bob_h).json() == []
    assert WorkoutService().get_pr_by_id(pr_id, alice["id"])["weight_kg"] == 80


def test_api_validation(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    future = client.post("/api/prs", json={"exercise": "Bench press", "weight_kg": 80, "recorded_date": TOMORROW},
                         headers=h)
    assert future.status_code == 400 and "future" in future.json()["detail"]
    assert client.post("/api/prs", json={"exercise": "Bench press", "weight_kg": 0, "recorded_date": TODAY},
                       headers=h).status_code == 422
    assert client.post("/api/prs", json={"exercise": "", "weight_kg": 80, "recorded_date": TODAY},
                       headers=h).status_code == 422
    # only spaces passes Pydantic but breaks the service rule -> 400
    assert client.post("/api/prs", json={"exercise": "   ", "weight_kg": 80, "recorded_date": TODAY},
                       headers=h).status_code == 400


def test_pr_from_api_is_shown_on_page(client, alice):
    h = api_headers(client, "alice", "alice-pw")
    client.post("/api/prs", json={"exercise": "Deadlift", "weight_kg": 140, "recorded_date": TODAY}, headers=h)
    web_login(client, "alice", "alice-pw")
    page = client.get("/prs").text
    assert "Deadlift" in page and "140 kg" in page


# ---------------------------------------------------------------- service
def test_best_prs_returns_heaviest_per_exercise(client):
    service = WorkoutService()
    uid = AuthService().register("carla", "carla-pw")
    d = date.today()
    service.save_pr(uid, "Bench press", 80, d - timedelta(days=10))
    service.save_pr(uid, "Bench press", 90, d - timedelta(days=5))
    service.save_pr(uid, "Bench press", 85, d)
    service.save_pr(uid, "Squat", 120, d)
    best = {b["exercise"]: b["weight_kg"] for b in service.get_best_prs(uid)}
    assert best == {"Bench press": 90, "Squat": 120}
    assert [p["weight_kg"] for p in service.list_prs(uid)][-1] == 80  # newest first

"""Server-rendered pages (FastAPI + Jinja2 + Bootstrap).

Request flow for every protected page (08A pattern):
    session cookie -> server-side session -> account -> permission check
    -> CSRF check (POST) -> existing service (same one the REST API uses).

Forms follow Post/Redirect/Get: success -> 303 redirect + flash message,
rejection -> the same form again with an error and the user's inputs kept.
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import date
from itertools import groupby
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, FastAPI, Form, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from services.admin_service import AdminService
from services.auth_service import AuthService
from services.errors import NotFoundError, ValidationError
from services.permissions import LOG_WORKOUTS, MANAGE_USERS, TRACK_BODYWEIGHT, Principal, principal_for
from services.weight_service import WeightService
from services.workout_service import WorkoutService
from web.sessions import (
    COOKIE_SECURE,
    SESSION_COOKIE,
    SESSION_TTL_SECONDS,
    Session,
    browser_sessions,
)

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
router = APIRouter(include_in_schema=False)

auth_service = AuthService()
workout_service = WorkoutService()
weight_service = WeightService()
admin_service = AdminService(workout_service, weight_service)

SET_ROWS = 15  # exercise rows shown on the "log workout" form
MAX_SETS_PER_ROW = 20  # upper limit of the "sets" field in one row


# --------------------------------------------------------------------------
# Session, login and permission helpers
# --------------------------------------------------------------------------
class LoginRequired(Exception):
    """Raised by browser_user(); turned into a redirect to /login."""


@dataclass
class BrowserContext:
    user: Principal
    session: Session


def _current_session(request: Request) -> Session | None:
    return browser_sessions.get(request.cookies.get(SESSION_COOKIE))


def _set_session_cookie(response, session: Session) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        session.id,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,  # not readable from JavaScript
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
    )


def browser_user(request: Request) -> BrowserContext:
    """Missing/expired session -> /login. Otherwise the signed-in account."""
    session = _current_session(request)
    user = principal_for(session.user_id) if session else None
    if session is None or user is None:
        raise LoginRequired()
    return BrowserContext(user=user, session=session)


def can_log_workouts(ctx: Annotated[BrowserContext, Depends(browser_user)]) -> BrowserContext:
    """Permission check BEFORE any workout service is called."""
    if LOG_WORKOUTS not in ctx.user.permissions:
        raise HTTPException(status_code=403, detail="Your account is not allowed to log workouts.")
    return ctx


def can_track_bodyweight(ctx: Annotated[BrowserContext, Depends(browser_user)]) -> BrowserContext:
    if TRACK_BODYWEIGHT not in ctx.user.permissions:
        raise HTTPException(status_code=403, detail="Your account is not allowed to track bodyweight.")
    return ctx


def can_manage_users(ctx: Annotated[BrowserContext, Depends(browser_user)]) -> BrowserContext:
    """Admin area: the role comes from the database, checked before AdminService is called."""
    if MANAGE_USERS not in ctx.user.permissions:
        raise HTTPException(status_code=403, detail="Only admins can open the admin area.")
    return ctx


SignedIn = Annotated[BrowserContext, Depends(browser_user)]
Lifter = Annotated[BrowserContext, Depends(can_log_workouts)]
WeightTracker = Annotated[BrowserContext, Depends(can_track_bodyweight)]
Admin = Annotated[BrowserContext, Depends(can_manage_users)]


def check_csrf(session: Session, token: str | None) -> None:
    """The hidden form token must match the token stored in the server-side session."""
    if not token or not secrets.compare_digest(str(token), session.csrf):
        raise HTTPException(status_code=403, detail="The form has expired. Reload the page and try again.")


def render(
    request: Request,
    template: str,
    context: dict[str, Any] | None = None,
    *,
    session: Session,
    user: Principal | None = None,
    status_code: int = 200,
):
    flashes = list(session.flashes)
    session.flashes.clear()
    response = templates.TemplateResponse(
        request,
        template,
        {"user": user, "csrf": session.csrf, "flashes": flashes, **(context or {})},
        status_code=status_code,
    )
    if request.cookies.get(SESSION_COOKIE) != session.id:
        _set_session_cookie(response, session)
    return response


def redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)  # 303: the browser follows with GET (PRG)


# --------------------------------------------------------------------------
# Home, login, register, logout
# --------------------------------------------------------------------------
@router.get("/")
def home(request: Request):
    session = _current_session(request)
    user = principal_for(session.user_id) if session else None
    if session is None or user is None:
        return redirect("/login")
    if LOG_WORKOUTS in user.permissions:
        return redirect("/workouts")
    if MANAGE_USERS in user.permissions:
        return redirect("/admin")
    return render(request, "home.html", session=session, user=user)


@router.get("/login")
def login_form(request: Request):
    session = _current_session(request)
    if session and session.user_id is not None:
        return redirect("/")
    session = session or browser_sessions.create()
    return render(request, "login.html", {"username": "", "error": None}, session=session)


def _start_user_session(old: Session | None, user_id: int, message: str) -> RedirectResponse:
    # New session id after login (prevents session fixation).
    if old:
        browser_sessions.delete(old.id)
    new = browser_sessions.create(user_id=user_id)
    new.flashes.append(("success", message))
    response = redirect("/")
    _set_session_cookie(response, new)
    return response


@router.post("/login")
def login_submit(
    request: Request,
    username: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
    csrf: Annotated[str, Form()] = "",
):
    session = _current_session(request)
    if session is None or not secrets.compare_digest(csrf, session.csrf):
        session = session or browser_sessions.create()
        return render(request, "login.html",
                      {"username": username, "error": "The form has expired. Please try again."},
                      session=session, status_code=400)
    try:
        user_id = auth_service.login(username, password)
    except ValueError as error:
        return render(request, "login.html", {"username": username, "error": str(error)},
                      session=session, status_code=400)
    return _start_user_session(session, user_id, f"Welcome back, {username.strip()}!")


@router.get("/register")
def register_form(request: Request):
    session = _current_session(request)
    if session and session.user_id is not None:
        return redirect("/")
    session = session or browser_sessions.create()
    return render(request, "register.html", {"username": "", "error": None}, session=session)


@router.post("/register")
def register_submit(
    request: Request,
    username: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
    password_repeat: Annotated[str, Form()] = "",
    csrf: Annotated[str, Form()] = "",
):
    session = _current_session(request)
    if session is None or not secrets.compare_digest(csrf, session.csrf):
        session = session or browser_sessions.create()
        return render(request, "register.html",
                      {"username": username, "error": "The form has expired. Please try again."},
                      session=session, status_code=400)
    try:
        if password != password_repeat:
            raise ValueError("The passwords do not match.")
        user_id = auth_service.register(username, password)
    except ValueError as error:
        return render(request, "register.html", {"username": username, "error": str(error)},
                      session=session, status_code=400)
    return _start_user_session(session, user_id, "Account created. Add your first exercise, then log a workout.")


@router.post("/logout")
def logout(request: Request, ctx: SignedIn, csrf: Annotated[str, Form()] = ""):
    check_csrf(ctx.session, csrf)
    browser_sessions.delete(ctx.session.id)
    response = redirect("/login")
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


# --------------------------------------------------------------------------
# Workouts
# --------------------------------------------------------------------------
def _blank_rows(count: int) -> list[dict[str, str]]:
    return [{"exercise_id": "", "sets": "", "weight_kg": "", "reps": ""} for _ in range(count)]


def _grouped_exercises(user_id: int) -> list[tuple[str, list[dict[str, Any]]]]:
    """Exercises grouped by muscle group (for <optgroup> and the exercises page)."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for ex in workout_service.list_available_exercises(user_id):
        groups.setdefault(ex["muscle_name"], []).append(ex)
    return list(groups.items())


def _form_context(user_id: int, values: dict[str, Any], error: str | None, workout_id: int | None = None):
    return {
        "values": values,
        "error": error,
        "workout_id": workout_id,
        "exercise_groups": _grouped_exercises(user_id),
        "muscles": workout_service.list_muscles(),
        "max_sets": MAX_SETS_PER_ROW,
        "today": date.today().isoformat(),
    }


def _read_workout_form(form) -> tuple[dict[str, Any], dict[str, Any] | None, str | None]:
    """Turn the submitted form into (values to show again, service input, error)."""
    exercises, weights, reps_list = form.getlist("exercise_id"), form.getlist("weight_kg"), form.getlist("reps")
    # "sets" is optional (older clients and tests do not send it): blank means 1 set.
    set_counts = form.getlist("sets") or [""] * len(exercises)
    rows = [
        {"exercise_id": e, "sets": n, "weight_kg": w, "reps": r}
        for e, n, w, r in zip(exercises, set_counts, weights, reps_list)
    ]
    values = {
        "workout_date": form.get("workout_date", ""),
        "notes": form.get("notes", ""),
        "muscle_ids": [str(m) for m in form.getlist("muscle_ids")],
        "rows": rows,
    }
    try:
        workout_date = date.fromisoformat(values["workout_date"])
    except ValueError:
        return values, None, "Enter a valid date."
    try:
        muscle_ids = [int(m) for m in values["muscle_ids"]]
    except ValueError:
        return values, None, "Unknown muscle group."

    grouped: dict[int, list[dict[str, Any]]] = {}
    for number, row in enumerate(rows, start=1):
        exercise, count, weight, reps = (row["exercise_id"].strip(), row["sets"].strip(),
                                         row["weight_kg"].strip(), row["reps"].strip())
        if not (exercise or count or weight or reps):
            continue  # empty row
        if not exercise:
            return values, None, f"Row {number}: choose an exercise."
        try:
            exercise_id = int(exercise)
            set_count = int(count) if count else 1             # optional, default 1
            reps_value = int(reps) if reps else None          # optional
            weight_value = float(weight.replace(",", ".")) if weight else None  # optional
        except ValueError:
            return values, None, f"Row {number}: enter sets and reps as whole numbers and the weight in kg."
        if not 1 <= set_count <= MAX_SETS_PER_ROW:
            return values, None, f"Row {number}: sets must be between 1 and {MAX_SETS_PER_ROW}."
        # One row = one exercise; "3 sets of 8 reps at 60 kg" becomes three identical sets.
        grouped.setdefault(exercise_id, []).extend(
            {"weight_kg": weight_value, "reps": reps_value} for _ in range(set_count)
        )

    data = {
        "workout_date": workout_date,
        "notes": values["notes"],
        "muscle_ids": muscle_ids,
        "entries": [{"exercise_id": k, "sets": v} for k, v in grouped.items()],
    }
    return values, data, None


@router.get("/workouts")
def workouts_week(request: Request, ctx: Lifter, week: int = 0):
    """Weekly overview: workouts of the week + muscle heatmap. ?week=1 is last week."""
    week = max(week, 0)
    overview = workout_service.week_overview(ctx.user.id, week)
    return render(request, "workouts_week.html", {"overview": overview}, session=ctx.session, user=ctx.user)


@router.get("/workouts/new")
def workout_new(request: Request, ctx: Lifter):
    values = {"workout_date": date.today().isoformat(), "notes": "", "muscle_ids": [], "rows": _blank_rows(SET_ROWS)}
    return render(request, "workout_form.html", _form_context(ctx.user.id, values, None),
                  session=ctx.session, user=ctx.user)


@router.post("/workouts")
async def workout_create(request: Request, ctx: Lifter):
    form = await request.form()
    check_csrf(ctx.session, form.get("csrf"))
    values, data, error = _read_workout_form(form)
    if data is not None:
        try:
            workout_id = workout_service.log_workout(ctx.user.id, **data)
        except ValueError as exc:
            error = str(exc)
    if error:
        return render(request, "workout_form.html", _form_context(ctx.user.id, values, error),
                      session=ctx.session, user=ctx.user, status_code=400)
    ctx.session.flashes.append(("success", "Workout saved."))
    return redirect(f"/workouts/{workout_id}")


def _get_own_workout(workout_id: int, user_id: int) -> dict[str, Any]:
    try:
        return workout_service.get_workout(workout_id, user_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Workout not found.")


@router.get("/workouts/{workout_id}")
def workout_detail(request: Request, workout_id: int, ctx: Lifter):
    workout = _get_own_workout(workout_id, ctx.user.id)
    return render(request, "workout_detail.html", {"workout": workout}, session=ctx.session, user=ctx.user)


@router.get("/workouts/{workout_id}/edit")
def workout_edit(request: Request, workout_id: int, ctx: Lifter):
    workout = _get_own_workout(workout_id, ctx.user.id)
    rows = []
    for e in workout["entries"]:
        if not e["sets"]:  # exercise without details
            rows.append({"exercise_id": str(e["exercise_id"]), "sets": "", "weight_kg": "", "reps": ""})
            continue
        # Identical sets in a row are shown as one row with a set count again.
        for (weight, reps), group in groupby(e["sets"], key=lambda s: (s["weight_kg"], s["reps"])):
            rows.append({
                "exercise_id": str(e["exercise_id"]),
                "sets": str(len(list(group))),
                "weight_kg": "" if weight is None else f"{weight:g}",
                "reps": "" if reps is None else str(reps),
            })
    rows += _blank_rows(max(SET_ROWS - len(rows), 2))
    values = {
        "workout_date": workout["workout_date"].isoformat(),
        "notes": workout["notes"] or "",
        "muscle_ids": [str(m) for m in workout["muscle_ids"]],
        "rows": rows,
    }
    return render(request, "workout_form.html", _form_context(ctx.user.id, values, None, workout_id),
                  session=ctx.session, user=ctx.user)


@router.post("/workouts/{workout_id}/edit")
async def workout_update(request: Request, workout_id: int, ctx: Lifter):
    form = await request.form()
    check_csrf(ctx.session, form.get("csrf"))
    _get_own_workout(workout_id, ctx.user.id)  # 404 before anything else
    values, data, error = _read_workout_form(form)
    if data is not None:
        try:
            workout_service.replace_workout(workout_id, ctx.user.id, **data)
        except NotFoundError:
            raise HTTPException(status_code=404, detail="Workout not found.")
        except ValueError as exc:
            error = str(exc)
    if error:
        return render(request, "workout_form.html", _form_context(ctx.user.id, values, error, workout_id),
                      session=ctx.session, user=ctx.user, status_code=400)
    ctx.session.flashes.append(("success", "Workout updated."))
    return redirect(f"/workouts/{workout_id}")


@router.post("/workouts/{workout_id}/delete")
def workout_delete(workout_id: int, ctx: Lifter, csrf: Annotated[str, Form()] = ""):
    check_csrf(ctx.session, csrf)
    try:
        workout_service.delete_workout(workout_id, ctx.user.id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Workout not found.")
    ctx.session.flashes.append(("success", "Workout deleted."))
    return redirect("/workouts")


# --------------------------------------------------------------------------
# Exercises (needed before sets can be logged)
# --------------------------------------------------------------------------
def _exercises_page(request: Request, ctx: BrowserContext, name: str = "", muscle_group_id: str = "",
                    error: str | None = None, status_code=200):
    return render(request, "exercises.html",
                  {"exercise_groups": _grouped_exercises(ctx.user.id), "muscles": workout_service.list_muscles(),
                   "name": name, "muscle_group_id": muscle_group_id, "error": error},
                  session=ctx.session, user=ctx.user, status_code=status_code)


@router.get("/exercises")
def exercises_list(request: Request, ctx: Lifter):
    return _exercises_page(request, ctx)


@router.post("/exercises")
def exercise_create(request: Request, ctx: Lifter,
                    name: Annotated[str, Form()] = "", muscle_group_id: Annotated[str, Form()] = "",
                    csrf: Annotated[str, Form()] = ""):
    check_csrf(ctx.session, csrf)
    try:
        muscle = int(muscle_group_id) if muscle_group_id else None
        workout_service.create_exercise(ctx.user.id, name, muscle)
    except ValueError as error:
        message = "Unknown muscle group." if "invalid literal" in str(error) else str(error)
        return _exercises_page(request, ctx, name, muscle_group_id, message, status_code=400)
    ctx.session.flashes.append(("success", f"Exercise '{name.strip()}' added."))
    return redirect("/exercises")


@router.post("/exercises/{exercise_id}/delete")
def exercise_delete(request: Request, exercise_id: int, ctx: Lifter, csrf: Annotated[str, Form()] = ""):
    check_csrf(ctx.session, csrf)
    try:
        workout_service.delete_exercise(exercise_id, ctx.user.id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Exercise not found.")
    except ValidationError as error:
        return _exercises_page(request, ctx, error=str(error), status_code=400)
    ctx.session.flashes.append(("success", "Exercise deleted."))
    return redirect("/exercises")


# --------------------------------------------------------------------------
# Bodyweight tracker (separate from workouts)
# --------------------------------------------------------------------------
def _parse_kg(value: str) -> float:
    try:
        return float((value or "").strip().replace(",", "."))
    except ValueError:
        raise ValidationError("Enter the weight in kg, e.g. 81.5.")


def _bodyweight_page(request: Request, ctx: BrowserContext, *, entry_values=None, goal_value=None,
                     entry_error=None, goal_error=None, status_code=200):
    summary = weight_service.summary(ctx.user.id)
    return render(request, "bodyweight.html", {
        "summary": summary,
        "today": date.today().isoformat(),
        "entry_values": entry_values or {"entry_date": date.today().isoformat(), "weight_kg": ""},
        "goal_value": goal_value if goal_value is not None else
                      ("" if summary["goal_kg"] is None else f"{summary['goal_kg']:g}"),
        "entry_error": entry_error,
        "goal_error": goal_error,
    }, session=ctx.session, user=ctx.user, status_code=status_code)


@router.get("/bodyweight")
def bodyweight(request: Request, ctx: WeightTracker):
    return _bodyweight_page(request, ctx)


@router.post("/bodyweight/entries")
def bodyweight_add(request: Request, ctx: WeightTracker,
                   entry_date: Annotated[str, Form()] = "", weight_kg: Annotated[str, Form()] = "",
                   csrf: Annotated[str, Form()] = ""):
    check_csrf(ctx.session, csrf)
    values = {"entry_date": entry_date, "weight_kg": weight_kg}
    try:
        try:
            day = date.fromisoformat(entry_date)
        except ValueError:
            raise ValidationError("Enter a valid date.")
        weight_service.add_entry(ctx.user.id, day, _parse_kg(weight_kg))
    except ValueError as error:
        return _bodyweight_page(request, ctx, entry_values=values, entry_error=str(error), status_code=400)
    ctx.session.flashes.append(("success", "Entry saved."))
    return redirect("/bodyweight")


@router.post("/bodyweight/goal")
def bodyweight_goal(request: Request, ctx: WeightTracker,
                    goal_kg: Annotated[str, Form()] = "", csrf: Annotated[str, Form()] = ""):
    check_csrf(ctx.session, csrf)
    try:
        weight_service.set_goal(ctx.user.id, _parse_kg(goal_kg))
    except ValueError as error:
        return _bodyweight_page(request, ctx, goal_value=goal_kg, goal_error=str(error), status_code=400)
    ctx.session.flashes.append(("success", "Goal saved."))
    return redirect("/bodyweight")


@router.post("/bodyweight/entries/{entry_id}/delete")
def bodyweight_delete(entry_id: int, ctx: WeightTracker, csrf: Annotated[str, Form()] = ""):
    check_csrf(ctx.session, csrf)
    try:
        weight_service.delete_entry(entry_id, ctx.user.id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Entry not found.")
    ctx.session.flashes.append(("success", "Entry deleted."))
    return redirect("/bodyweight")


# --------------------------------------------------------------------------
# Personal records (PRs). Same WorkoutService methods as /api/prs.
# --------------------------------------------------------------------------
def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value or "")
    except ValueError:
        raise ValidationError("Enter a valid date.")


def _prs_page(request: Request, ctx: BrowserContext, *, values=None, error=None, status_code=200):
    user_id = ctx.user.id
    best = workout_service.get_best_prs(user_id)
    return render(request, "prs.html", {
        "exercise_groups": _grouped_exercises(user_id),
        "best": best,
        "history": workout_service.list_prs(user_id),
        "today": date.today().isoformat(),
        "values": values or {"exercise": "", "weight_kg": "", "recorded_date": date.today().isoformat()},
        "error": error,
    }, session=ctx.session, user=ctx.user, status_code=status_code)


def _get_own_pr(pr_id: int, user_id: int) -> dict[str, Any]:
    try:
        return workout_service.get_pr_by_id(pr_id, user_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Personal record not found.")


@router.get("/prs")
def prs(request: Request, ctx: Lifter):
    return _prs_page(request, ctx)


@router.post("/prs")
def pr_create(request: Request, ctx: Lifter,
              exercise: Annotated[str, Form()] = "", weight_kg: Annotated[str, Form()] = "",
              recorded_date: Annotated[str, Form()] = "", csrf: Annotated[str, Form()] = ""):
    check_csrf(ctx.session, csrf)
    values = {"exercise": exercise, "weight_kg": weight_kg, "recorded_date": recorded_date}
    try:
        workout_service.save_pr(ctx.user.id, exercise, _parse_kg(weight_kg), _parse_date(recorded_date))
    except ValueError as error:
        return _prs_page(request, ctx, values=values, error=str(error), status_code=400)
    ctx.session.flashes.append(("success", "PR saved."))
    return redirect("/prs")


def _pr_edit_page(request: Request, ctx: BrowserContext, pr: dict[str, Any], values: dict[str, str],
                  error: str | None = None, status_code: int = 200):
    return render(request, "pr_edit.html",
                  {"pr": pr, "values": values, "error": error, "today": date.today().isoformat()},
                  session=ctx.session, user=ctx.user, status_code=status_code)


@router.get("/prs/{pr_id}/edit")
def pr_edit(request: Request, pr_id: int, ctx: Lifter):
    pr = _get_own_pr(pr_id, ctx.user.id)
    values = {"weight_kg": f"{pr['weight_kg']:g}", "recorded_date": pr["date"].isoformat()}
    return _pr_edit_page(request, ctx, pr, values)


@router.post("/prs/{pr_id}/edit")
def pr_update(request: Request, pr_id: int, ctx: Lifter,
              weight_kg: Annotated[str, Form()] = "", recorded_date: Annotated[str, Form()] = "",
              csrf: Annotated[str, Form()] = ""):
    check_csrf(ctx.session, csrf)
    pr = _get_own_pr(pr_id, ctx.user.id)  # 404 before anything else
    values = {"weight_kg": weight_kg, "recorded_date": recorded_date}
    try:
        workout_service.update_pr(pr_id, ctx.user.id, _parse_kg(weight_kg), _parse_date(recorded_date))
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Personal record not found.")
    except ValueError as error:
        return _pr_edit_page(request, ctx, pr, values, str(error), status_code=400)
    ctx.session.flashes.append(("success", "PR updated."))
    return redirect("/prs")


@router.post("/prs/{pr_id}/delete")
def pr_delete(pr_id: int, ctx: Lifter, csrf: Annotated[str, Form()] = ""):
    check_csrf(ctx.session, csrf)
    try:
        workout_service.delete_pr(pr_id, ctx.user.id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Personal record not found.")
    ctx.session.flashes.append(("success", "PR deleted."))
    return redirect("/prs")


# --------------------------------------------------------------------------
# Admin area. Admins look up normal users and correct or delete their
# entries. Every route checks the role first (Admin dependency -> 403), then
# calls AdminService, which checks the role again and reuses WorkoutService /
# WeightService with the target user's id, so ownership rules still apply.
# --------------------------------------------------------------------------
def _admin_target(ctx: BrowserContext, username: str) -> dict[str, Any]:
    try:
        return admin_service.get_user(ctx.user.id, username)
    except PermissionError:
        raise HTTPException(status_code=403, detail="Only admins can open the admin area.")
    except NotFoundError:
        raise HTTPException(status_code=404, detail="User not found.")


def _admin_user_page(request: Request, ctx: BrowserContext, username: str, *,
                     goal_value: str | None = None, error: str | None = None, status_code: int = 200):
    data = admin_service.get_user_entries(ctx.user.id, username)
    goal = data["weight_goal"]
    pr_rows = [
        {"exercise": name, **record}
        for name, records in data["personal_records"].items()
        for record in records
    ]
    pr_rows.sort(key=lambda r: r["date"], reverse=True)
    return render(request, "admin_user.html", {
        "target": data["user"],
        "workouts": data["workout_details"],
        "exercises": data["exercises"],
        "prs": pr_rows,
        "weights": data["weight_entries"],
        "goal_value": goal_value if goal_value is not None else ("" if goal is None else f"{goal:g}"),
        "error": error,
    }, session=ctx.session, user=ctx.user, status_code=status_code)


def _admin_delete(ctx: BrowserContext, username: str, csrf: str, action, what: str) -> RedirectResponse:
    check_csrf(ctx.session, csrf)
    target = _admin_target(ctx, username)
    try:
        action(ctx.user.id, target["id"])
    except NotFoundError:
        raise HTTPException(status_code=404, detail=f"{what} not found.")
    except ValidationError as error:
        ctx.session.flashes.append(("danger", str(error)))
        return redirect(f"/admin/users/{quote(target['username'], safe='')}")
    ctx.session.flashes.append(("success", f"{what} of {target['username']} deleted."))
    return redirect(f"/admin/users/{quote(target['username'], safe='')}")


@router.get("/admin")
def admin_users(request: Request, ctx: Admin, q: str = ""):
    users = admin_service.search_users(ctx.user.id, q)
    return render(request, "admin_users.html", {"users": users, "q": q}, session=ctx.session, user=ctx.user)


@router.get("/admin/users/{username}")
def admin_user(request: Request, username: str, ctx: Admin):
    target = _admin_target(ctx, username)
    return _admin_user_page(request, ctx, target["username"])


@router.post("/admin/users/{username}/workouts/{workout_id}/delete")
def admin_workout_delete(username: str, workout_id: int, ctx: Admin, csrf: Annotated[str, Form()] = ""):
    return _admin_delete(ctx, username, csrf,
                         lambda admin_id, user_id: admin_service.delete_workout(admin_id, user_id, workout_id),
                         "Workout")


@router.post("/admin/users/{username}/prs/{pr_id}/delete")
def admin_pr_delete(username: str, pr_id: int, ctx: Admin, csrf: Annotated[str, Form()] = ""):
    return _admin_delete(ctx, username, csrf,
                         lambda admin_id, user_id: admin_service.delete_pr(admin_id, user_id, pr_id),
                         "Personal record")


@router.post("/admin/users/{username}/bodyweight/{entry_id}/delete")
def admin_weight_delete(username: str, entry_id: int, ctx: Admin, csrf: Annotated[str, Form()] = ""):
    return _admin_delete(ctx, username, csrf,
                         lambda admin_id, user_id: admin_service.delete_weight_entry(admin_id, user_id, entry_id),
                         "Bodyweight entry")


@router.post("/admin/users/{username}/exercises/{exercise_id}/delete")
def admin_exercise_delete(username: str, exercise_id: int, ctx: Admin, csrf: Annotated[str, Form()] = ""):
    return _admin_delete(ctx, username, csrf,
                         lambda admin_id, user_id: admin_service.delete_exercise(admin_id, user_id, exercise_id),
                         "Exercise")


@router.post("/admin/users/{username}/goal")
def admin_goal(request: Request, username: str, ctx: Admin,
               goal_kg: Annotated[str, Form()] = "", csrf: Annotated[str, Form()] = ""):
    check_csrf(ctx.session, csrf)
    target = _admin_target(ctx, username)
    try:
        admin_service.set_weight_goal(ctx.user.id, target["id"], _parse_kg(goal_kg))
    except ValueError as error:
        return _admin_user_page(request, ctx, target["username"], goal_value=goal_kg,
                                error=str(error), status_code=400)
    ctx.session.flashes.append(("success", f"Weight goal of {target['username']} saved."))
    return redirect(f"/admin/users/{quote(target['username'], safe='')}")


# --------------------------------------------------------------------------
# Wiring
# --------------------------------------------------------------------------
def install_pages(app: FastAPI) -> None:
    # Bootstrap 5.3.3 is served locally, so the app also works offline.
    app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
    app.include_router(router)

    @app.exception_handler(LoginRequired)
    async def _login_required(request: Request, exc: LoginRequired):
        return redirect("/login")

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        # The REST API keeps FastAPI's JSON errors; browser pages get an HTML page.
        if request.url.path.startswith("/api") or request.url.path in ("/docs", "/openapi.json", "/redoc"):
            return await http_exception_handler(request, exc)
        session = _current_session(request) or browser_sessions.create()
        user = principal_for(session.user_id)
        return render(request, "error.html", {"status": exc.status_code, "detail": exc.detail},
                      session=session, user=user, status_code=exc.status_code)

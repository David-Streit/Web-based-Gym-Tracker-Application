# Gym Progress Tracker - Web Edition

**Current stage:** Integration / submission readiness (coaching on 7 December 2026). One README is kept and updated throughout the project. Sections 1-2 are the Milestone 1 design draft; section 3 documents the current implementation, section 4 what we checked, and section 5 the progress, open issues and questions.

**Quick links:** [Run it](#31-run-the-current-version) · [Architecture](#32-architecture) · [API](#34-rest-api-contract) · [Security](#35-security) · [Checks and tests](#4-what-we-checked) · [Status and questions](#5-progress-and-questions-for-coaching)

## Project overview

The Gym Progress Tracker is an application for recreational lifters who want to record what they actually lift (exercises, sets, weight and reps) and see how their training develops over time. Most people track progress with photos or memory; few write down numbers, so they cannot tell whether they are progressing, stagnating or neglecting muscle groups.

We are **not starting from zero**. In the Advanced Programming module our group built a local Python application with NiceGUI, SQLAlchemy and SQLite: [georgvondembussche/Advanced_Programming](https://github.com/georgvondembussche/Advanced_Programming). It already supports registration/login, workout sessions with trained muscle groups, a weekly muscle heatmap, personal records (PRs) and body-weight tracking.

In this module we transform it into a proper **web-based application**:

- a documented **REST API** (FastAPI, as in class) that exposes the existing business logic and data independently of the user interface,
- a web frontend that is usable **on a phone in the gym** as well as on desktop (decided: server-rendered pages with FastAPI + Jinja2 + Bootstrap, see section 3),
- a small number of **new features**, starting with logging exercises and sets inside a workout (see *Initial scope*).

### Team and initial responsibilities

| Member | Initial responsibility | Next action |
|---|---|---|
| David Streit | Coordination and README | Keep decisions, questions and the milestone commit together; set up the new repository |
| Benno Busche | Users and workflow | Refine the "log a workout" workflow and the user stories below |
| Tim Freyvogel | Sketches and interaction | Sketch mobile screens for the workflow (new workout, add sets, confirmation) |
| Georg von dem Bussche | Data and API exploration | Maintain the sample JSON in `docs/examples/` and map existing services to proposed operations |

These are starting responsibilities, not permanent silos. Everyone reviews each other's work and should be able to explain the whole draft. Responsibilities will be rotated as needed.

## 1. Analysis (Milestone 1)

### Scenario, users and goals

- **Situation or problem:** Lifters train several times a week but rarely record numbers. Without a record of weight and reps they cannot apply progressive overload deliberately, do not notice plateaus and do not see which muscle groups they neglect. Spreadsheets and paper notes are inconvenient to use between sets.
- **Intended users:**
  - *Beginner lifter* - wants structure and a simple way to log a session without a spreadsheet.
  - *Intermediate lifter* - wants to see per-exercise progress, PRs and weekly training balance to decide when to increase weight or volume.
  - Each user only sees their own data; there is no public content in the first scope (an optional public landing page may follow).
- **Proposed benefit:** Logging a session takes a minute on a phone; the app turns the logged sets into useful feedback (weekly muscle heatmap, volume, new PRs) instead of the user having to calculate it.
- **What exists from Advanced Programming:**
  - The current version stores a workout session as *date + notes + selected muscle groups* (one session per day). Exercises exist as a per-user list, and PRs are entered manually on a separate page. **Sets, weight and reps are not yet stored per session**, so progress cannot be derived from training data.
  - The UI and logic run in one NiceGUI process; there is no API that another client could use.
- **Initial scope:** *Log a workout session with exercises and sets* - create, view, edit and delete one's own sessions through the API, and see the result in the weekly overview. This is the core entity for the API minimum (CRUD with business rules and access checks).
- **Can wait:** automatic PR detection from logged sets, progress charts per exercise based on sets, body-weight tracker migration, workout templates/routines, rest timer, CSV export, admin-managed global exercise library, integrations (e.g. Strava).

### User stories

1. As a **lifter**, I want to register and log in, so that my training data stays private.
2. As a **lifter**, I want to log a workout with the exercises, sets, weight and reps I did, so that I have an exact record of my training instead of relying on memory.
3. As a **lifter**, I want to edit or delete a logged workout, so that I can correct mistakes made between sets.
4. As a **lifter**, I want to see my workouts of the current week and a muscle heatmap, so that I notice which muscle groups I am neglecting.
5. As a **lifter**, I want to add my own exercises with a muscle group, so that I can log machines or variations that are not in the default list.
6. As a **lifter**, I want to use the app on my phone in the gym, so that I can log sets right after doing them.
7. *(later)* As a **lifter**, I want the app to tell me when a logged set is a new personal record, so that I don't have to maintain PRs separately.

**Outside the initial scope:** nutrition/calorie tracking, social features (sharing, following), trainer/coach roles, payment.

### First workflow: log a workout session

| Step | User / role | Action | Information needed | Expected result or feedback |
|---|---|---|---|---|
| 1 | Lifter | Logs in | Username, password | Dashboard with recent sessions; error message on invalid credentials |
| 2 | Lifter | Opens "New workout" | Workout date (defaults to today) | Empty session form; warning if a session already exists for that date (offer to open it instead) |
| 3 | Lifter | Adds an exercise | Exercise from own list (search/select) | Exercise card appears, showing its muscle group |
| 4 | Lifter | Adds sets to the exercise | Weight in kg (decimal), reps (whole number) | Set row is listed with its number; inline error if reps ≤ 0 or weight < 0 |
| 5 | Lifter | Repeats steps 3–4, optionally adds notes | Further exercises and sets, notes | Running summary: number of sets, total volume, muscle groups hit |
| 6 | Lifter | Saves the workout | Complete session | Confirmation with the saved session; dashboard and weekly heatmap updated |
| 7 | Lifter | Opens the weekly overview | Current week (default) | Sessions of the week and heatmap with intensity per muscle group |

**Exceptions worth discussing:**

- *Exercise not in the list* — should the lifter be able to create it inline during step 3 (faster in the gym) or only on the exercise page (simpler)?
- *Session already exists for that date* — the current app rejects a second session per day. Lifters who train twice a day (e.g. cardio in the morning, weights in the evening) cannot record this. Keep the rule or drop it?
- *Lost connection while logging in the gym* — should unsaved sets be kept in the browser until the save succeeds?
- *Exercise deleted later* — what happens to past sessions that reference it (block deletion, or keep history and hide the exercise)?

## 2. Design

> This section is the **Milestone 1 design draft**. It is kept for traceability; where the implementation differs, section 3 describes the current state and section 5 lists the decisions that changed.

### Screens and navigation

The existing NiceGUI screens are our starting point (see screenshots in the [Advanced Programming repository](https://github.com/georgvondembussche/Advanced_Programming/tree/main/static/New%20UI)): login, register, dashboard, new/edit workout, weekly summary with heatmap, PR tracker and weight tracker.

For the first workflow we are sketching three **mobile-first** screens (sketches will be added to `docs/sketches/`):

1. **New workout** - date picker (today preselected), "Add exercise" button with a searchable list, notes field.
   *Feedback:* warning banner if a session for this date already exists.
2. **Exercise card with sets** - one card per exercise, each with a compact row per set (weight, reps) and an "Add set" button that copies the previous set's values to save typing. Large touch targets for use between sets.
   *Feedback:* inline validation per field; running total of sets and volume at the bottom.
3. **Saved / summary** - confirmation, list of exercises and sets, muscle groups hit, link to the weekly overview.
   *Feedback:* clear error message if saving failed, with the entered data still on screen.

Navigation: a bottom navigation bar on mobile (Dashboard · New workout · Week · Profile) and a side or top bar on desktop, consistent across all pages.

### Domain concepts and example data

Sample JSON (fictional data) is stored in [`docs/examples/`](docs/examples/). The `*-milestone1.json` files are the original design draft; the files without that suffix match the implemented API (see section 3.4):

- [`exercises.json`](docs/examples/exercises.json) — a user's exercise list (built-in and custom)
- [`workout-session-request.json`](docs/examples/workout-session-request.json) — what the client sends to create a workout
- [`workout-session-response.json`](docs/examples/workout-session-response.json) — what the server returns after saving

Create request (excerpt):

```json
{
  "workout_date": "2026-09-28",
  "notes": "Push day, last bench set to failure",
  "entries": [
    {
      "exercise_id": 12,
      "sets": [
        { "weight_kg": 70.0, "reps": 8 },
        { "weight_kg": 75.0, "reps": 6 }
      ]
    }
  ]
}
```

**Important fields and references:**

| Concept | Fields (type) | References / notes |
|---|---|---|
| User | `id` (int), `username` (string), password hash | Owner of all other data. Not part of request bodies: the user is taken from the login, so nobody can write into another user's data by changing an ID. |
| MuscleGroup | `id` (int), `name` (string), `svg_key` (string) | Fixed list of 7 groups seeded by the app (Legs, Chest, Back, Shoulders, Biceps, Triceps, Abs); `svg_key` links to the body heatmap. |
| Exercise | `id` (int), `name` (string), `muscle_group_id` (int), `is_custom` (bool) | **New:** each exercise gets a primary muscle group. Currently exercises have no muscle group. |
| WorkoutSession | `id` (int), `workout_date` (date, ISO `YYYY-MM-DD`), `notes` (string, optional) | Belongs to one user. Existing entity. |
| Set (*new*) | `set_number` (int), `weight_kg` (float), `reps` (int) | Belongs to one session **and** one exercise. Grouped by exercise as `entries` in JSON. |
| Derived values | `muscle_groups`, `total_volume_kg`, `new_personal_records` | Calculated by the server, not sent by the client. Volume = Σ weight × reps. |

**Uncertainties:**

- Should the muscle groups of a session be **derived from its exercises** (proposed) or still selected manually as in the current version? Deriving them removes double input but loses sessions without exercises (e.g. "quick leg day, didn't log details").
- One muscle group per exercise is a simplification (a bench press also trains triceps and shoulders). Secondary muscle groups would make the heatmap more accurate but the data model more complex.
- Should default exercises be **global** (shared by all users, `is_custom: false`) or copied per user? The current version stores them per user.
- Bodyweight exercises (pull-ups): store `weight_kg: 0` or the added weight only?

### Business rules and possible operations

**Rules (draft, in plain language):**

- A workout date may not be in the future. *(existing rule)*
- A workout must contain at least one exercise with at least one set. *(replaces the existing rule "select at least one muscle group")*
- Reps must be a whole number ≥ 1; weight must be ≥ 0 kg (0 = bodyweight) and below a plausibility limit (e.g. 500 kg) to catch typos.
- An exercise used in a workout must belong to the logged-in user (or be a default exercise).
- Users can only read, change and delete their own workouts, exercises and records; another user's ID returns "not found".
- *Exception:* a session for the same date already exists → currently rejected; open question whether to allow it.
- *Exception:* a logged set is heavier than the stored best for that exercise → the save still succeeds and the response lists it as a new PR (later feature).

Today these rules are enforced in the service layer (`services/workout_service.py` raises `ValueError`). The plan is to keep them there so that both the API and the web interface use the same checks; where exactly each rule is enforced will be documented at milestone 2.

**Proposed operations (draft, not final endpoints):**

| User goal | Proposed action | Example input | Expected output | Open question |
|---|---|---|---|---|
| Log in | Create a login session/token | Username, password | Confirmation and access to own data; error on wrong credentials | Session cookie or token? (wait for security sessions) |
| See my exercises | Read list of exercises | – | Default and custom exercises with muscle group | Global defaults or per user? |
| Add a custom exercise | Create exercise | Name, muscle group | New exercise with ID; error if name already exists | Inline creation during logging? |
| Log a workout | Create workout session | Date, notes, exercises with sets (see JSON) | Saved session with ID, volume, muscle groups | Allow two sessions per day? |
| Review my history | Read list of my sessions | Optional date range | Sessions, newest first | Paging needed? |
| Inspect one workout | Read one session | Session ID | Session with all sets | – |
| Correct a mistake | Change a session | Session ID, updated date/notes/sets | Updated session; validation errors as above | Replace all sets at once or edit single sets? |
| Remove a workout | Remove a session | Session ID | Confirmation; session no longer listed | Undo option in the UI? |
| See weekly balance | Read weekly summary | Any date in the week | Sessions, count and intensity per muscle group | Week starts Monday (current implementation) |

Workout sessions are the **core entity** for which the API will provide full CRUD. Exercises are a second candidate; PRs and body weight already exist and can be added to the API later.

### Inspiration from existing apps or APIs - optional

- **Strong / Hevy** (mobile workout loggers): the "add set copies the previous set" interaction and large inputs designed for use between sets are what we want to adopt for our mobile screens. We want to improve on them by putting the weekly muscle balance (heatmap) front and centre rather than hiding it in statistics.
- **wger** (open-source workout manager with a public REST API, [wger.de](https://wger.de)): its exercise data links exercises to primary and secondary muscles, which is relevant to our open question about secondary muscle groups. We do not plan to integrate it.

## 3. Implementation (current state)

### 3.1 Run the current version

Everything runs as **one process**: a FastAPI application that serves both the web pages and the REST API. Python 3.11+ is required.

```bash
cd Advanced_Programming-main
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn api.main:app --reload
```

| What | Where |
|---|---|
| Web app | http://127.0.0.1:8000/ → redirects to the login page. Register a fictional account, then use "Log workout". |
| API documentation (Swagger / OpenAPI) | http://127.0.0.1:8000/docs → **Authorize** with username and password to get a bearer token |
| Tests | `python -m pytest` (run from `Advanced_Programming-main/`) |
| Database | SQLite file `Advanced_Programming-main/data/gym_tracker.db`, created on first start (git-ignored). Delete it to start fresh. Older databases are upgraded automatically on startup. |
| Admin account | Created on first start. Set `ADMIN_USERNAME` / `ADMIN_PASSWORD` before the first start; otherwise a local-only default is used (see `db/engine.py`). Admins cannot log workouts or bodyweight (403). |
| HTTPS deployments | Set `COOKIE_SECURE=1` so the session cookie is only sent over HTTPS. |

**GitHub Codespaces:** open a Codespace on `main`, run the commands above (a virtual environment is optional there), then open port **8000** in the *Ports* tab (globe icon). Each new Codespace needs the `pip install` once.

**Sample data:** no seed users are created. Register any fictional user; about 55 common exercises (with muscle groups) and the 7 muscle groups are seeded automatically. Fictional request/response examples are in [`docs/examples/`](docs/examples/).

### 3.2 Architecture

```
Browser (HTML forms, Bootstrap)            API client (Swagger /docs, curl, tests)
        │  session cookie + CSRF token               │  Authorization: Bearer <token>
        ▼                                            ▼
web/pages.py  (Jinja2 page routes)        api/routes/*.py  (JSON REST routes)
        │  login → permission check                  │  token → permission check
        └──────────────────┬─────────────────────────┘
                           ▼
          services/  (WorkoutService, WeightService, AuthService)
          business rules, validation, ownership checks
                           ▼
          models/ + db/  (SQLAlchemy ORM, SQLite)
```

- **Frontend choice:** server-rendered HTML with **FastAPI + Jinja2 + Bootstrap 5** (course slides 07/07A). Reasons: no separate JavaScript build, forms work on any phone browser, the same Python services can be reused directly, and login with a server-side session matches the course's security pattern (08A). The old NiceGUI interface (`ui/`, started with `python main.py`) still exists but is no longer developed.
- **One set of business rules:** the Jinja page routes and the REST API routes never touch the database. Both call the same service methods (for example `WorkoutService.log_workout`), so validation and ownership checks are identical for both.
- **HTML is produced on the server** (`web/templates/`, shared `base.html` with the navigation). The browser does not call the JSON API; it submits forms to the page routes, which call the services and render or redirect.
- **Forms** follow Post/Redirect/Get: success → 303 redirect + flash message (no duplicate on refresh); rejection → the same form with the error message and all inputs kept (status 400).

| Folder | Responsibility |
|---|---|
| `api/main.py` | Creates the app, registers API routers and the web pages |
| `api/routes/`, `api/schemas/` | REST endpoints and Pydantic request/response models (OpenAPI) |
| `web/pages.py`, `web/templates/`, `web/static/` | Page routes, Jinja2 templates, CSS and the locally served Bootstrap |
| `web/sessions.py` | Server-side browser sessions and API tokens |
| `services/` | Business logic: workouts, exercises, bodyweight, login, permissions |
| `models/`, `db/` | SQLAlchemy models, engine, startup migration and seed data |
| `tests/` | pytest tests (unit, database, integration, web + API security) |

### 3.3 Features in the web app

| Tab | What the user can do | Screenshot |
|---|---|---|
| Workouts | Weekly overview: the week's workouts (date, number of sets, exercises, muscle groups), arrows to move between weeks, and a muscle heatmap (green = trained once that week, yellow = twice, red = three times or more) | [desktop](docs/screenshots/weekly-overview.png), [mobile](docs/screenshots/weekly-overview-mobile.png) |
| Log workout | Date, notes, muscle groups, and rows of exercise + weight + reps. Everything is optional except: at least one muscle group or one exercise. View, edit and delete a workout afterwards | [form](docs/screenshots/log-workout.png) |
| Exercises | About 55 built-in exercises grouped by muscle group plus own exercises (optional muscle group). Both can be deleted from the own list | – |
| Personal records | Save a PR (exercise from the own list, weight, date), best PR per exercise as cards, full history newest first; edit weight and date, delete | [desktop](docs/screenshots/personal-records.png), [mobile](docs/screenshots/personal-records-mobile.png) |
| Bodyweight tracker | Daily weight entries, goal weight, current / goal / remaining, progress bar and history | [page](docs/screenshots/bodyweight.png) |
| Login / Register | Account creation, sign in, sign out; eye button to show the typed password | – |

**Data model changes since Milestone 1** (see [`models/`](Advanced_Programming-main/models/)):

| Table | Change |
|---|---|
| `workout_sets` (new) | One row per set: `workout_session_id`, `exercise_id`, `set_number`, `weight_kg` (optional), `reps` (optional). A row without weight and reps records that the exercise was done. |
| `exercises` | `user_id` may now be empty (= built-in exercise for everyone); new optional `muscle_group_id` |
| `hidden_exercises` (new) | Built-in exercises a user removed from their own list |
| `workout_sessions`, `session_muscles`, `weight_entries`, `weight_goals`, `users` | Unchanged from Advanced Programming |

Muscle groups shown for a workout (and counted in the heatmap) = the ticked muscle groups **plus** the muscle groups of its exercises.

### 3.4 REST API contract

The OpenAPI contract is generated from the implementation and served at `/docs` and `/openapi.json`. Every endpoint except login and health needs `Authorization: Bearer <token>`.

| Method and path | Purpose | Success | Typical errors |
|---|---|---|---|
| `POST /api/auth/token` | Exchange username + password (form fields) for an opaque token (8 h) | 200 | 401 |
| `GET /api/workouts` | All own workouts with exercises and sets, newest first | 200 | 401, 403 |
| `GET /api/workouts/{id}` | One workout | 200 | 404 (missing or another user's) |
| `POST /api/workouts` | Create a workout ([request](docs/examples/workout-session-request.json), [response](docs/examples/workout-session-response.json)) | 201 | 400 rule broken, 422 invalid field |
| `PUT /api/workouts/{id}` | Replace date, notes, muscle groups and all sets | 200 | 400, 404, 422 |
| `DELETE /api/workouts/{id}` | Delete a workout | 204 | 404 |
| `GET /api/exercises` | Built-in (not hidden) and own exercises ([example](docs/examples/exercises.json)) | 200 | 401, 403 |
| `POST /api/exercises` | Add an own exercise (`name`, optional `muscle_group_id`) | 201 | 400 |
| `DELETE /api/exercises/{id}` | Delete own exercise / hide a built-in one | 200 | 400 (used in a workout), 404 |
| `GET /api/bodyweight` | Current, start and goal weight, remaining, progress, history | 200 | 401, 403 |
| `POST /api/bodyweight/entries` | Add an entry (`entry_date`, `weight_kg`); same date replaces it | 201 | 400, 422 |
| `GET` / `PUT` / `DELETE /api/bodyweight/entries/{id}` | Read, change or delete one entry | 200 / 200 / 204 | 404 |
| `PUT /api/bodyweight/goal` | Set the goal weight | 200 | 422 |
| `GET /api/prs` | All own personal records, newest first | 200 | 401, 403 |
| `GET /api/prs/best` | Best (heaviest) PR per exercise | 200 | 401, 403 |
| `POST /api/prs` | Save a PR (`exercise`, `weight_kg`, `recorded_date`) | 201 | 400 rule broken, 422 invalid field |
| `GET` / `PUT` / `DELETE /api/prs/{id}` | Read one PR, change its `weight_kg` and `recorded_date`, or delete it | 200 / 200 / 204 | 400, 404 (missing or another user's), 422 |
| `GET /api/muscles` | All muscle groups (`id`, `name`, `svg_key`); reference data, admins may read it too | 200 | 401 |
| `GET /api/overview/week?offset=0` | One week Monday-Sunday: its workouts and per muscle group `count` and heatmap `level` (0 = not trained, 1 = once, 2 = twice, 3 = three or more). `offset` 0 = this week, 1 = last week, ... Same data as the `/workouts` page | 200 | 400 (negative offset), 401, 403, 422 (offset not a number) |
| `GET /api/health` | Health check | 200 | – |

**Core entity with full CRUD:** workout sessions (including their sets).

**Business rules (implemented in `services/workout_service.py` and `services/weight_service.py`):**

- A workout date may not be in the future; one workout per user and day.
- A workout needs at least one muscle group or one exercise. Sets, weight and reps are optional; if given, reps are 1-1000 and weight 0-1000 kg.
- Only own or built-in (not hidden) exercises can be used. An own exercise that is used in a logged workout cannot be deleted; a built-in one is only hidden.
- Bodyweight entries: 0-500 kg, not in the future, one per day.
- Personal records: exercise name required (max 100 characters), weight 0-1000 kg, not in the future. Several PRs per exercise are allowed; the heaviest is shown as the best.
- Users can only read, change and delete their own data; another user's id answers like a missing one (404).

**Trace of one operation** (Milestone 2 / 3 prompt): *log a workout*

| Step | What happens | Code |
|---|---|---|
| User action | Lifter fills in the "Log workout" form (date, exercise rows with weight/reps) and presses *Save workout* | `web/templates/workout_form.html` |
| Request | Browser sends `POST /workouts` (form fields + hidden CSRF token + session cookie). The API equivalent is `POST /api/workouts` with JSON | `web/pages.py: workout_create`, `api/routes/workouts.py: create_workout` |
| Checks | Session → user; permission `workouts:log` (admins → 403); CSRF token; form/JSON parsed into entries | `web/pages.py`, `api/dependencies.py` |
| Business rule + storage | `WorkoutService.log_workout` checks the rules above, then saves one `workout_sessions` row, its `workout_sets` and `session_muscles` rows in SQLite | `services/workout_service.py` |
| Result | Web: 303 redirect to the workout page with "Workout saved."; on a broken rule the form is shown again with the message and inputs kept. API: 201 with the saved workout | `web/templates/workout_detail.html` |

**What is kept only in memory:** browser sessions and API tokens (`web/sessions.py`). They are lost when the server restarts (users simply log in again). All other data is stored in SQLite and survives restarts.

### 3.5 Security

Login and permissions follow the course's 08A pattern.

| Check | Web pages | REST API |
|---|---|---|
| Passwords | Hashed with `pwdlib` (Argon2). Hashes from the Advanced Programming version (PBKDF2) are still accepted | same |
| Identity | Login form; new random session id in an HttpOnly, SameSite=Lax cookie; session data stays on the server | `POST /api/auth/token` → opaque bearer token |
| Not signed in | Redirect to `/login` | 401 |
| Permission (role assigned on the server from the database, `services/permissions.py`) | 403 page for admins on workout and bodyweight pages | 403 |
| Ownership (another user's id) | 404 | 404 |
| CSRF | Hidden token in every POST form, compared with the server-side session; mismatch → 403, nothing saved | Not needed (no cookies) |
| Input validation | Business rules in the services; errors shown in the form (400) | Pydantic (422) and services (400) |

Not done yet: rate limiting of login attempts, persistent session storage, HTTPS (depends on hosting).

## 4. What we checked

**Automated tests:** `python -m pytest` → **218 passed** (14 December 2026). The web and API security cases are in [`tests/test_web_and_api_security.py`](Advanced_Programming-main/tests/test_web_and_api_security.py); older unit, database and integration tests from Advanced Programming still pass. The personal records tracker (page, API, ownership, CSRF, validation, best PR per exercise) is covered in [`tests/test_personal_records.py`](Advanced_Programming-main/tests/test_personal_records.py).

**Systematic access tests:** [`tests/test_api_access.py`](Advanced_Programming-main/tests/test_api_access.py) checks **every** REST endpoint from one list with `pytest.mark.parametrize`: 401 without a token and with an invalid token, 403 for the admin, 404 for another user's id and for an unknown id (the other user's data stays unchanged), 422 for invalid input and 400 for broken business rules. A further test compares the list with the endpoints in the OpenAPI schema, so a new endpoint fails the suite until it is added to the checks. [`tests/test_web_access.py`](Advanced_Programming-main/tests/test_web_access.py) does the same for the pages: signed out → redirect to `/login`, admin → 403 on the tracking pages, every form post without or with a wrong CSRF token → 403 and nothing saved.

| Case | Action or input | Expected result | Observed result |
|---|---|---|---|
| Success (web) | Log a workout with two exercises and three sets | Redirect to the saved workout, "Workout saved.", shown in the weekly overview | As expected (test `test_log_workout_end_to_end`, manual check in browser on desktop and phone) |
| Success (API) | `POST /api/workouts` with [this request](docs/examples/workout-session-request.json) | 201, workout with id, sets and `total_volume_kg` | 201, [this response](docs/examples/workout-session-response.json); readable with `GET /api/workouts/{id}` |
| Rejected rule | Same date again | 400 "You already have a tracked training for this day.", nothing saved | As expected; still one workout stored |
| Rejected rule | Date in the future | 400 "Workout date cannot be in the future." | As expected |
| Invalid input (web) | Reps = 0 in the form | Form shown again with error, notes and weights kept | As expected (`test_invalid_workout_keeps_inputs`) |
| Not signed in | `GET /api/workouts` without token / open `/workouts` | 401 / redirect to login | As expected |
| Wrong role | Admin opens `/workouts` or calls `/api/workouts` | 403 | As expected |
| Ownership | User A requests, edits or deletes user B's workout or bodyweight entry | 404, B's data unchanged | As expected (`test_api_ownership`, `test_other_users_workout_is_not_reachable_by_id`) |
| CSRF | Form post without token | 403, nothing saved | As expected |
| Upgrade | Start the new version with a database created by the previous version | Old workouts and sets kept, new tables added | As expected (manual check) |
| Limitation | Restart the server while logged in | User has to log in again | Expected with in-memory sessions; documented above |

## 5. Progress and questions for coaching

- **Changed since Milestone 1:** frontend decided (Jinja2 server-rendered pages instead of NiceGUI); sets/weight/reps stored per workout; login with server-side sessions, CSRF and roles; REST API with bearer tokens; built-in exercise catalog; muscle groups can come from exercises *or* be ticked; sets, weight and reps became optional (feedback from our own testing); bodyweight tracker moved to the web app.
- **Working now:** the full "log a workout" journey on desktop and phone (log, view, edit, delete, weekly overview with heatmap), exercises, bodyweight tracker; REST API with CRUD on workouts, plus the muscle-group list and the weekly overview; personal records tracker (page and API); 218 automated tests.
- **Outstanding:**
  - Personal records (PR tracker) and the admin pages exist only in the old NiceGUI interface.
  - "Add set" button that copies the previous row (the form currently has 8 fixed rows).
  - Sessions and tokens are in memory; no login rate limiting.
  - Clean-up: duplicate files in the repository root of `Advanced_Programming-main/` (`workouts.py`, `exercises.py`, `dependencies.py`, `test_fastapi_health.py`) and committed `.nicegui/` storage files; remove the old NiceGUI code once nothing depends on it.
  - Deployment/hosting not decided yet.
  - Sketches folder and updated ERD.
- **Questions:**
  1. Another user's workout returns **404** (so its existence is not revealed). Is that acceptable as the ownership check, or do you expect 403?
  2. Are in-memory sessions acceptable for the submission, or should sessions be stored in the database?
  3. Should we keep the rule "one workout per day"?
- **Next step:** [action, responsible person, how we check it - to be filled in after the coaching]

### Decisions, open questions and next steps

| Question / decision | Current position | Next step / person |
|---|---|---|
| Which application do we build? | **Decided:** extend the Gym Progress Tracker from Advanced Programming | – |
| Backend technology | **Decided:** FastAPI, reusing the SQLAlchemy models and service layer | – |
| Frontend technology | **Decided (Dec 2026):** FastAPI + Jinja2 + Bootstrap, server-rendered; NiceGUI is no longer developed | Remove old NiceGUI code - [Name] |
| How to store sets, weight and reps | **Implemented:** `workout_sets` table; weight and reps optional | Update ERD - [Name] |
| Muscle groups per session | **Implemented:** ticked muscle groups plus muscle groups of the exercises | – |
| Default exercises | **Implemented:** global built-in catalog, hideable per user | – |
| Two sessions per day | Still forbidden | Ask in coaching |
| PR tracking | Manual PR page only in NiceGUI; automatic detection from sets later | [Name] |
| Database | SQLite for local reproducibility | Revisit when choosing hosting |
| Login | **Implemented:** server-side session (web) and bearer token (API) | Persistent sessions? (coaching question) |

### Milestone progress

| Milestone | Available evidence | Status |
|---|---|---|
| 1 - Design draft | Sections 1-2, sample JSON in `docs/examples/*-milestone1.json` | Done |
| 2 - Contract and backend | Section 3.4, OpenAPI at `/docs`, tests | Done |
| 3 - Integration | Sections 3.1-3.3, 4; screenshots in `docs/screenshots/` | Connected workflow working |
| Submission readiness | This README, security checks, outstanding list | In progress (coaching 7 Dec) |

### Individual contributions

The assessment asks for documented individual contributions. Commit counts do not measure individual effort.

| Member | Main contributions | Can explain |
|---|---|---|
| David Streit | [to be filled in] | [parts of the code] |
| Benno Busche | Personal records tracker in the web app and REST API: service validation and errors (`services/workout_service.py`, PR section), `api/routes/personal_records.py`, `api/schemas/personal_records.py`, `/prs` pages in `web/pages.py`, `web/templates/prs.html` and `pr_edit.html`, tests in `tests/test_personal_records.py` | How `POST /prs` travels from the form through CSRF check and `WorkoutService.save_pr` to the database and back (PRG); why another user's PR answers 404 and not 403; what the CSRF token protects against |
| Tim Freyvogel | REST endpoints for the muscle-group list and the weekly overview (`api/routes/overview.py`, `api/schemas/overview.py`); systematic access and error test suites for API and web (`tests/test_api_access.py`, `tests/test_web_access.py`) | 401 vs 403 vs 404 and why another user's data answers 404; how a bearer token gets from `/api/auth/token` to `current_principal`; table-driven tests with `parametrize` |
| Georg von dem Bussche | [to be filled in] | [parts of the code] |

## 6. References and acknowledgements

- **Previous project:** [Gym Progress Tracker (Advanced Programming, FS26)](https://github.com/georgvondembussche/Advanced_Programming) - our own earlier work; data model, services, validation rules, heatmap and screenshots are reused and adapted here.
- **Libraries:** FastAPI, Uvicorn, Jinja2, Bootstrap 5.3 (served locally from `web/static/vendor/`, MIT licence), SQLAlchemy, pwdlib (Argon2), python-multipart, pytest, httpx. Old interface: NiceGUI.
- **Course pattern:** login, session, CSRF and permission handling follow the Station Bar security walkthrough (slides 08A).
- **Inspiration:** Strong, Hevy, wger (see section 2).
- **Course material:** Web-based Applications HS26 lecture slides and README template.
- **AI assistance:** Claude was used to draft this README and the sample JSON from our existing repository and the course template; the content was reviewed and adapted by the team.

Template lineage: the earlier [Pizzeria Reference Project](https://github.com/FHNW-INT/Pizzeria_Reference_Project) organised documentation around analysis, design, implementation, execution and project management. This template updates that structure for the HS26 Python/FastAPI teaching path.


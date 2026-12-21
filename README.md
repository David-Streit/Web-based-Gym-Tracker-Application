# Gym Progress Tracker - Web Edition

Group project for **Web-based Applications HS26** (FHNW School of Business, BIT). A web application for recreational lifters to log what they actually lift (exercises, sets, weight and reps), see which muscle groups they trained this week, and follow their personal records and bodyweight. It is built with FastAPI, Jinja2 and Bootstrap, has a documented REST API, and stores its data with SQLAlchemy and SQLite.

## Submission at a glance

| What | Where |
|---|---|
| Source code | This repository. The application is in [`Advanced_Programming-main/`](Advanced_Programming-main/) |
| Run it locally | [Section 3: Run the application](#3-run-the-application) |
| REST API documentation | OpenAPI / Swagger at `http://127.0.0.1:8000/docs` once the app is running. Overview in [section 6](#6-rest-api) |
| Design and model diagrams | [Architecture](#4-architecture), [ERD](#5-data-model) and [workflow](#first-workflow-log-a-workout-session) |
| Tests and checks | [Section 8: Testing and checks](#8-testing-and-checks) |
| Team and individual contributions | [Section 10: Team and contributions](#10-team-and-contributions) |
| Presentation recording (max 20 min) | **(https://fhnw365-my.sharepoint.com/:f:/g/personal/david_streit_students_fhnw_ch/IgCY9h2Jw8RET4ft4NGond8lAbjhoiReEGxkifK2mcFHzf0?e=dTq1bA)** · outline in [`docs/presentation-outline.md`](docs/presentation-outline.md) |
| Deployed application | Not deployed (public hosting is optional). The app is meant to be run locally (see section 3) |
| Low-code / no-code exports | None. Everything is our own code plus the open-source libraries listed in [section 12](#12-references-and-acknowledgements) |

## Contents

1. [Problem, users and scope](#1-problem-users-and-scope)
2. [Design](#2-design)
3. [Run the application](#3-run-the-application)
4. [Architecture](#4-architecture)
5. [Data model](#5-data-model)
6. [REST API](#6-rest-api)
7. [Features and one traced interaction](#7-features-and-one-traced-interaction)
8. [Testing and checks](#8-testing-and-checks)
9. [Security](#9-security)
10. [Team and contributions](#10-team-and-contributions)
11. [Decisions, milestones and known limitations](#11-decisions-milestones-and-known-limitations)
12. [References and acknowledgements](#12-references-and-acknowledgements)

## 1. Problem, users and scope

### Problem and value

Lifters train several times a week but rarely record numbers. Without a record of weight and reps they cannot apply progressive overload deliberately, they do not notice plateaus, and they do not see which muscle groups they neglect. Spreadsheets and paper notes are inconvenient between sets.

Our app makes logging a session take about a minute on a phone. It turns the logged sets into feedback: a weekly muscle heatmap, sets and volume per workout, personal records and bodyweight progress.

### Starting point

We did **not start from zero**. In the Advanced Programming module our group built a local Python application with NiceGUI, SQLAlchemy and SQLite: [georgvondembussche/Advanced_Programming](https://github.com/georgvondembussche/Advanced_Programming). It had login, workout sessions with ticked muscle groups, a weekly heatmap, a PR page and a bodyweight tracker. It stored no sets, weight or reps, and the interface and logic ran in one NiceGUI process with no API.

In this module we turned it into a web application:

- a documented **REST API** (FastAPI) that uses the business logic and data independently of the interface,
- a **server-rendered web interface** (Jinja2 + Bootstrap) that works on a phone in the gym and on desktop,
- new features: **exercises, sets, weight and reps inside a workout**, a built-in exercise catalog, a weekly overview, and an admin area.

### Users and roles

| Role | Who | What they may do |
|---|---|---|
| Visitor | Not signed in | Register and sign in. No other data is public. |
| Lifter (`user`) | Beginner or intermediate recreational lifter | Log, view, edit and delete their own workouts, exercises, personal records and bodyweight entries. They never see other users' data. |
| Admin (`admin`) | Operator of the app | Search normal users and correct or delete their entries. Admins do not track workouts themselves (rule kept from the Advanced Programming version). |

The role comes from the database (`users.is_admin`) and is never sent by the browser.

### User stories

1. As a **lifter**, I want to register and sign in, so that my training data stays private.
2. As a **lifter**, I want to log a workout with the exercises, sets, weight and reps I did, so that I have an exact record instead of relying on memory.
3. As a **lifter**, I want to edit or delete a logged workout, so that I can correct mistakes made between sets.
4. As a **lifter**, I want to see my workouts of the week and a muscle heatmap, so that I notice which muscle groups I neglect.
5. As a **lifter**, I want to add my own exercises with a muscle group, and hide built-in ones I never use, so that my list fits my gym.
6. As a **lifter**, I want to save personal records and see my best lift per exercise, so that I know what to beat.
7. As a **lifter**, I want to track my bodyweight against a goal, so that I see my progress.
8. As a **lifter**, I want to use the app on my phone in the gym and on my laptop at home, with the same navigation.
9. As an **admin**, I want to find a user and delete wrong or inappropriate entries, so that the data stays correct, without being able to do this as a normal user.

**Outside the scope:** nutrition tracking, social features, trainer/coach roles, payment, automatic PR detection from logged sets.

### First workflow: log a workout session

This is the core workflow from Milestone 1. It is implemented as designed, with the changes noted under [Decisions](#11-decisions-milestones-and-known-limitations).

| Step | User / role | Action | Information needed | Expected result or feedback |
|---|---|---|---|---|
| 1 | Lifter | Signs in | Username, password | Weekly overview; error message on invalid credentials |
| 2 | Lifter | Opens "Log workout" | Workout date (today preselected) | Workout form |
| 3 | Lifter | Chooses exercises (one per row, up to 15 rows) | Exercise from the catalog or own list, grouped by muscle group | Exercise selected in the row; its muscle group is ticked automatically |
| 4 | Lifter | Enters sets | Number of sets, weight in kg and reps (all optional) | Inline error if a value is invalid; the inputs are kept |
| 5 | Lifter | Optionally ticks muscle groups and adds notes | Muscle groups, notes | - |
| 6 | Lifter | Saves the workout | Complete form | "Workout saved." and the workout page with sets and volume; an error (e.g. a second workout on the same day) keeps all inputs |
| 7 | Lifter | Opens the weekly overview | Current week, arrows for earlier weeks | Workouts of the week and the heatmap (green = once, yellow = twice, red = three or more times) |

## 2. Design

### From sketch to interface

At Milestone 1 we sketched three mobile-first screens: a new-workout form, exercise cards with set rows, and a saved summary. The interface follows that plan with server-rendered pages: one form with exercise / sets / weight / reps rows, then a detail page with the saved sets, sets count and volume. On a phone the navigation collapses into a menu, and tables scroll horizontally. Screenshots are in [`docs/screenshots/`](docs/screenshots/) and listed in [section 7](#7-features-and-one-traced-interaction).

### Example data

Fictional JSON examples are in [`docs/examples/`](docs/examples/). The `*-milestone1.json` files are the original design draft. The files without that suffix match the implemented API:

- [`exercises.json`](docs/examples/exercises.json): a user's exercise list (built-in and custom)
- [`workout-session-request.json`](docs/examples/workout-session-request.json): what a client sends to `POST /api/workouts`
- [`workout-session-response.json`](docs/examples/workout-session-response.json): what the server returns

```json
{
  "workout_date": "2026-09-28",
  "notes": "Push day, last bench set to failure",
  "entries": [
    { "exercise_id": 12, "sets": [ { "weight_kg": 70.0, "reps": 8 }, { "weight_kg": 75.0, "reps": 6 } ] }
  ]
}
```

The user is never part of a request body. It is taken from the login, so nobody can write into another user's data by changing an id.

### Business rules

The rules live in the service layer (`services/`), so the web pages and the API apply the same checks.

- A workout date may not be in the future. There is one workout per user and day.
- A workout needs at least one muscle group or one exercise. Sets, weight and reps are optional. If given, reps are 1-1000 and weight 0-1000 kg.
- Only own or built-in (not hidden) exercises can be used. An own exercise that is used in a logged workout cannot be deleted. A built-in exercise is only hidden for that user.
- Muscle groups of a workout (and the heatmap) = the ticked muscle groups **plus** the muscle groups of its exercises.
- Bodyweight entries are 0-500 kg, not in the future, one per day (a second entry for the same day replaces the first).
- Personal records need an exercise name (max 100 characters) and a weight of 0-1000 kg, and cannot be in the future. Several PRs per exercise are allowed; the heaviest is shown as the best.
- Users can only read, change and delete their own data. Another user's id answers like a missing one (404).
- Admins cannot track workouts, PRs or bodyweight (403). Only admins can use the admin area (403 for everyone else). Admin accounts cannot be managed through the admin area.

### Inspiration

- **Strong / Hevy** (mobile workout loggers): large inputs designed for use between sets. We put the weekly muscle balance (heatmap) on the start page instead of hiding it in statistics.
- **wger** ([wger.de](https://wger.de)): links exercises to muscles, which informed our "one primary muscle group per exercise" decision. We do not integrate it.

## 3. Run the application

Everything runs as **one process**: a FastAPI application that serves the web pages and the REST API. You need **Python 3.11 or newer** and `git`.

```bash
git clone https://github.com/David-Streit/Web-based-Gym-Tracker-Application.git
cd Web-based-Gym-Tracker-Application/Advanced_Programming-main
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn api.main:app --reload
```

Keep the `uvicorn` process running, then open:

| What | Where |
|---|---|
| Web app | http://127.0.0.1:8000/ (redirects to the login page) |
| API documentation (Swagger / OpenAPI) | http://127.0.0.1:8000/docs. Click **Authorize**, enter a username and password, then try the endpoints |
| OpenAPI JSON | http://127.0.0.1:8000/openapi.json |
| Health check | http://127.0.0.1:8000/api/health |

**Run the tests** (from `Advanced_Programming-main/`, with the virtual environment active):

```bash
python -m pytest
```

The tests use an in-memory database and do not touch your local data.

**Accounts and sample data**

- **Lifter:** register any fictional account on the start page. The 7 muscle groups and about 55 common exercises are created automatically on first start.
- **Admin:** one admin account is created on first start. Set `ADMIN_USERNAME` and `ADMIN_PASSWORD` before the first start to choose the credentials. Without them, the local development default from [`db/engine.py`](Advanced_Programming-main/db/engine.py) is used (`admin` / `admin123`). Change it for anything other than a local demo.
- **Database:** SQLite file `Advanced_Programming-main/data/gym_tracker.db`, created on first start and git-ignored. Delete it to start fresh. Databases from older versions are upgraded automatically.

**Configuration (environment variables, all optional)**

| Variable | Purpose | Default |
|---|---|---|
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | Credentials of the admin account created on first start | Local default (see above) |
| `COOKIE_SECURE` | Set to `1` when the app is served over HTTPS, so the session cookie is only sent over HTTPS | `0` |

**GitHub Codespaces:** open a Codespace on `main`, run the commands above (a virtual environment is optional there), then open port **8000** in the *Ports* tab (globe icon).

**Suggested check for evaluators (about 5 minutes):**

1. Register `anna` / any password. Open *Log workout*, pick two exercises with a few sets, save. You see the workout page with sets and volume.
2. Open *Workouts*: the workout and the heatmap for this week appear. Try to log a second workout for today: the form comes back with an error and your inputs.
3. Add a PR under *Personal records* and an entry under *Bodyweight tracker*.
4. Sign out, sign in as the admin. You land on *Admin*. Open `anna`, delete the PR. Opening `/workouts` as admin answers 403.
5. In `/docs`, authorize as `anna` and call `GET /api/workouts`: the same workout comes back as JSON. Calling it without authorizing answers 401.

## 4. Architecture

```
Browser (HTML forms, Bootstrap)            API client (Swagger /docs, curl, tests)
        │  session cookie + CSRF token               │  Authorization: Bearer <token>
        ▼                                            ▼
web/pages.py  (Jinja2 page routes)        api/routes/*.py  (JSON REST routes)
        │  login → permission check (403)            │  token (401) → permission check (403)
        └──────────────────┬─────────────────────────┘
                           ▼
   services/  WorkoutService · WeightService · AuthService · AdminService
              business rules, validation, ownership checks (404)
                           ▼
          models/ + db/  (SQLAlchemy ORM, SQLite)
```

- **Frontend choice:** server-rendered HTML with **FastAPI + Jinja2 + Bootstrap 5** (course slides 07/07A). There is no JavaScript build, forms work on any phone browser, the Python services are reused directly, and a server-side session matches the course's security pattern (08A). Bootstrap is served from `web/static/vendor/`, so the app also works offline. The only JavaScript is a few lines in the workout form that tick the muscle group of a chosen exercise; the form also works without it.
- **One set of business rules:** page routes and API routes never touch the database. Both call the same service methods (for example `WorkoutService.log_workout`), so validation and ownership checks are identical.
- **HTML is produced on the server** (`web/templates/`, shared `base.html` with the navigation). The browser does not call the JSON API. It submits forms to the page routes, which call the services and render or redirect.
- **Forms follow Post/Redirect/Get:** success → 303 redirect and a flash message (no duplicate on refresh). Rejection → the same form with the error and all inputs kept (status 400).
- **Layers and tiers:** the three logical layers (presentation, business logic, data access) run in one deployed tier (one Uvicorn process), with SQLite as a file next to it.

| Folder (in `Advanced_Programming-main/`) | Responsibility |
|---|---|
| `api/main.py` | Creates the app, registers the API routers and the web pages |
| `api/routes/`, `api/schemas/`, `api/responses.py` | REST endpoints, Pydantic request/response models and documented error responses (OpenAPI) |
| `api/dependencies.py` | Bearer token → account → permission check for the API |
| `web/pages.py`, `web/templates/`, `web/static/` | Page routes, Jinja2 templates, CSS and the local Bootstrap |
| `web/sessions.py` | Server-side browser sessions and API tokens |
| `services/` | Business logic: workouts, exercises, PRs, bodyweight, login, roles and permissions, admin |
| `models/`, `db/` | SQLAlchemy models, engine, startup migration and seed data |
| `tests/` | pytest tests (unit, database, integration, web and API access and security) |

## 5. Data model

The relational model as implemented in [`models/`](Advanced_Programming-main/models/). Every table except `muscle_groups` belongs to a user, which is how ownership is checked.

```mermaid
erDiagram
    users ||--o{ workout_sessions : logs
    users ||--o{ exercises : "creates (custom)"
    users ||--o{ hidden_exercises : hides
    users ||--o{ personal_records : records
    users ||--o{ weight_entries : weighs
    users ||--o| weight_goals : sets
    workout_sessions ||--o{ workout_sets : contains
    workout_sessions ||--o{ session_muscles : "ticks"
    muscle_groups ||--o{ session_muscles : ""
    muscle_groups |o--o{ exercises : "primary muscle"
    exercises ||--o{ workout_sets : "used in"
    exercises ||--o{ hidden_exercises : ""

    users {
        int id PK
        string username UK
        string password_hash
        bool is_admin
    }
    workout_sessions {
        int id PK
        int user_id FK
        date workout_date
        text notes "optional"
    }
    workout_sets {
        int id PK
        int workout_session_id FK
        int exercise_id FK
        int set_number
        float weight_kg "optional"
        int reps "optional"
    }
    exercises {
        int id PK
        int user_id FK "empty = built-in"
        string name
        int muscle_group_id FK "optional"
    }
    hidden_exercises {
        int id PK
        int user_id FK
        int exercise_id FK
    }
    muscle_groups {
        int id PK
        string name UK
        string svg_key UK
    }
    session_muscles {
        int id PK
        int workout_session_id FK
        int muscle_group_id FK
    }
    personal_records {
        int id PK
        int user_id FK
        string exercise_name
        float weight_kg
        date recorded_date
    }
    weight_entries {
        int id PK
        int user_id FK
        date entry_date
        float weight_kg
    }
    weight_goals {
        int id PK
        int user_id FK, UK
        float goal_kg
    }
```

**Changes since Advanced Programming:**

| Table | Change |
|---|---|
| `workout_sets` (new) | One row per set. Weight and reps are optional, so a row without them records that the exercise was done. Deleted with its workout (cascade). |
| `exercises` | `user_id` may be empty (= built-in exercise for everyone). New optional `muscle_group_id`. |
| `hidden_exercises` (new) | Built-in exercises a user removed from their own list. Unique per user and exercise. |
| `users` | `is_admin` flag (server-assigned role). |
| `workout_sessions`, `session_muscles`, `personal_records`, `weight_entries`, `weight_goals` | Unchanged. |

The same diagram as an image for slides: [`docs/diagrams/erd.png`](docs/diagrams/erd.png) (source: [`erd.mmd`](docs/diagrams/erd.mmd)). The old diagrams from the Advanced Programming version are still in [`Advanced_Programming-main/static/`](Advanced_Programming-main/static/) for comparison.

## 6. REST API

The OpenAPI contract is generated from the code and served at `/docs` and `/openapi.json`. Every endpoint documents the errors it really returns (`api/responses.py`), and the test suite checks this (see section 8). Every endpoint except login and health needs `Authorization: Bearer <token>`.

Status codes used everywhere: **401** no or invalid token · **403** signed in, but the role does not allow it · **404** does not exist or belongs to another user · **400** a business rule was broken · **422** invalid or missing field (Pydantic).

| Method and path | Purpose | Success | Errors |
|---|---|---|---|
| **Auth** | | | |
| `POST /api/auth/token` | Exchange username + password (form fields) for an opaque bearer token (8 h) | 200 | 401, 422 |
| **Workouts** (core entity, full CRUD) | | | |
| `GET /api/workouts` | Own workouts with exercises and sets, newest first | 200 | 401, 403 |
| `POST /api/workouts` | Create a workout ([request](docs/examples/workout-session-request.json), [response](docs/examples/workout-session-response.json)) | 201 | 400, 401, 403, 422 |
| `GET /api/workouts/{workout_id}` | One workout | 200 | 401, 403, 404 |
| `PUT /api/workouts/{workout_id}` | Replace date, notes, muscle groups and all sets | 200 | 400, 401, 403, 404, 422 |
| `DELETE /api/workouts/{workout_id}` | Delete a workout | 204 | 401, 403, 404 |
| **Exercises** | | | |
| `GET /api/exercises` | Built-in (not hidden) and own exercises ([example](docs/examples/exercises.json)) | 200 | 401, 403 |
| `POST /api/exercises` | Add an own exercise (`name`, optional `muscle_group_id`) | 201 | 400, 401, 403, 422 |
| `DELETE /api/exercises/{exercise_id}` | Delete an own exercise or hide a built-in one | 200 | 400 (used in a workout), 401, 403, 404 |
| **Personal records** | | | |
| `GET /api/prs` | Own PRs, newest first | 200 | 401, 403 |
| `GET /api/prs/best` | Best (heaviest) PR per exercise | 200 | 401, 403 |
| `POST /api/prs` | Save a PR (`exercise`, `weight_kg`, `recorded_date`) | 201 | 400, 401, 403, 422 |
| `GET /api/prs/{pr_id}` | One PR | 200 | 401, 403, 404 |
| `PUT /api/prs/{pr_id}` | Change `weight_kg` and `recorded_date` | 200 | 400, 401, 403, 404, 422 |
| `DELETE /api/prs/{pr_id}` | Delete a PR | 204 | 401, 403, 404 |
| **Bodyweight** | | | |
| `GET /api/bodyweight` | Current, start and goal weight, remaining, progress, history | 200 | 401, 403 |
| `POST /api/bodyweight/entries` | Add an entry (`entry_date`, `weight_kg`); the same date replaces it | 201 | 400, 401, 403, 422 |
| `GET /api/bodyweight/entries/{entry_id}` | One entry | 200 | 401, 403, 404 |
| `PUT /api/bodyweight/entries/{entry_id}` | Change an entry | 200 | 400, 401, 403, 404, 422 |
| `DELETE /api/bodyweight/entries/{entry_id}` | Delete an entry | 204 | 401, 403, 404 |
| `PUT /api/bodyweight/goal` | Set the goal weight | 200 | 400, 401, 403, 422 |
| **Reference data and overview** | | | |
| `GET /api/muscles` | All muscle groups (`id`, `name`, `svg_key`). Any signed-in account, admins included | 200 | 401 |
| `GET /api/overview/week?offset=0` | One week (Monday-Sunday): its workouts and per muscle group `count` and heatmap `level` (0-3). `offset` 0 = this week, 1 = last week. Same data as the `/workouts` page | 200 | 400 (negative offset), 401, 403, 422 |
| **Admin** (role `admin` only) | | | |
| `GET /api/admin/users?q=` | Normal users (admins are never listed) with their number of workouts | 200 | 401, 403 |
| `DELETE /api/admin/users/{username}/workouts/{workout_id}` | Delete one workout of a normal user | 204 | 401, 403, 404 |
| **Health** | | | |
| `GET /api/health` | Health check, no login | 200 | - |

**What is kept only in memory:** browser sessions and API tokens (`web/sessions.py`). They are lost when the server restarts (users simply sign in again). All other data is stored in SQLite.

## 7. Features and one traced interaction

### Pages

| Page | What the user can do | Screenshot |
|---|---|---|
| Workouts | Weekly overview: the week's workouts (date, sets, exercises, muscle groups), arrows to move between weeks, muscle heatmap | [desktop](docs/screenshots/weekly-overview.png), [mobile](docs/screenshots/weekly-overview-mobile.png) |
| Log workout | Date, notes, muscle groups and up to 15 rows of exercise + sets + weight + reps (3 sets × 8 reps at 60 kg is saved as three sets). Choosing an exercise ticks its muscle group. View, edit and delete a workout afterwards | [form](docs/screenshots/log-workout.png) |
| Exercises | About 55 built-in exercises grouped by muscle group plus own exercises; delete own ones, hide built-in ones | - |
| Personal records | Save a PR, best PR per exercise as cards, full history; edit and delete | [desktop](docs/screenshots/personal-records.png), [mobile](docs/screenshots/personal-records-mobile.png) |
| Bodyweight tracker | Daily weight entries, goal, current / goal / remaining, progress bar, history | [page](docs/screenshots/bodyweight.png) |
| Admin (admins only) | Search users; per user: workouts, PRs, bodyweight entries and custom exercises with delete buttons, set the weight goal | [user list](docs/screenshots/admin-users-desktop.png), [one user, mobile](docs/screenshots/admin-user-mobile.png) |
| Login / Register | Create an account, sign in, sign out; eye button to show the typed password | - |

### Trace of one interaction: log a workout

| Step | What happens | Code |
|---|---|---|
| User action | The lifter fills in the *Log workout* form (date, exercise rows with sets, weight and reps) and presses *Save workout* | [`web/templates/workout_form.html`](Advanced_Programming-main/web/templates/workout_form.html) |
| Request | The browser sends `POST /workouts` with the form fields, the hidden CSRF token and the session cookie. The API equivalent is `POST /api/workouts` with JSON and a bearer token | [`web/pages.py`](Advanced_Programming-main/web/pages.py) `workout_create`, [`api/routes/workouts.py`](Advanced_Programming-main/api/routes/workouts.py) `create_workout` |
| Checks | Session → account; permission `workouts:log` (admins get 403); CSRF token (wrong → 403); the form is parsed into entries, and a row with *sets* = 3 becomes three identical sets (`_read_workout_form`) | `web/pages.py` `can_log_workouts`, `check_csrf`; [`api/dependencies.py`](Advanced_Programming-main/api/dependencies.py) |
| Business rule and storage | `WorkoutService.log_workout` checks the rules (date not in the future, one workout per day, own exercises, value ranges), then saves one `workout_sessions` row with its `workout_sets` and `session_muscles` rows in one transaction | [`services/workout_service.py`](Advanced_Programming-main/services/workout_service.py) |
| Result | Web: 303 redirect to the workout page with "Workout saved.". On a broken rule the form comes back (400) with the message and all inputs kept. API: 201 with the saved workout, or 400 with `detail` | [`web/templates/workout_detail.html`](Advanced_Programming-main/web/templates/workout_detail.html) |

## 8. Testing and checks

**Automated tests:** `python -m pytest` → **307 passed** (21 December 2026).

| Test file | What it covers |
|---|---|
| [`test_api_access.py`](Advanced_Programming-main/tests/test_api_access.py) | Every REST endpoint from one table (`pytest.mark.parametrize`): 401 without and with an invalid token, 403 for the wrong role, 404 for another user's id and an unknown id (the other user's data stays unchanged), 422 and 400. Checks that the OpenAPI schema lists every endpoint and documents its 401/403/404 errors, so a new endpoint cannot skip these checks |
| [`test_web_access.py`](Advanced_Programming-main/tests/test_web_access.py) | Every page: signed out → redirect to `/login`; admin → 403 on tracking pages; every form post without or with a wrong CSRF token → 403 and nothing saved |
| [`test_web_and_api_security.py`](Advanced_Programming-main/tests/test_web_and_api_security.py) | The "log a workout" journey end to end on the pages and the API, PRG, errors keep inputs, ownership; the 15-row form, the sets field expanding into identical sets, invalid set counts and set fields without an exercise |
| [`test_personal_records.py`](Advanced_Programming-main/tests/test_personal_records.py) | PR page and API: validation, best PR per exercise, ownership, CSRF |
| [`test_admin_area.py`](Advanced_Programming-main/tests/test_admin_area.py) | Admin pages and admin API: 303/401 signed out, 403 for lifters, listing and search, deletes, CSRF, ownership through the admin URL (404), invalid goal keeps input |
| [`test_admin.py`](Advanced_Programming-main/tests/test_admin.py) | `AdminService` rules: admin seeded once, admins are not listed or editable, non-admins are rejected |
| `test_unit.py`, `test_db.py`, `test_integration.py`, `test_fastapi_health.py` | Older unit, database and integration tests from Advanced Programming, still passing |

**Selected checks** (automated unless marked manual):

| Case | Action or input | Expected result | Observed result |
|---|---|---|---|
| Success (web) | Log a workout with two exercises and three sets | Redirect to the saved workout, "Workout saved.", shown in the weekly overview | As expected (`test_log_workout_end_to_end`; manual check on desktop and phone) |
| Success (API) | `POST /api/workouts` with [this request](docs/examples/workout-session-request.json) | 201, workout with id, sets and `total_volume_kg` | 201, [this response](docs/examples/workout-session-response.json); readable with `GET /api/workouts/{id}` |
| Rejected rule | A second workout on the same date | 400 "You already have a tracked training for this day.", nothing saved | As expected; still one workout stored |
| Rejected rule | Date in the future | 400 "Workout date cannot be in the future." | As expected |
| Invalid input (web) | Reps = 0 in the form | Form shown again with the error, notes and weights kept | As expected (`test_invalid_workout_keeps_inputs`) |
| Not signed in | `GET /api/workouts` without token / open `/workouts` | 401 / redirect to login | As expected |
| Wrong role | Admin opens `/workouts` or calls `/api/workouts`; lifter opens `/admin` or calls `/api/admin/users` | 403 | As expected |
| Ownership | User A reads, edits or deletes user B's workout, PR or bodyweight entry | 404, B's data unchanged | As expected (`test_404_for_another_users_record`) |
| Ownership (admin) | Admin deletes Alice's workout through Bob's admin URL | 404, workout kept | As expected (`test_admin_cannot_delete_entry_through_other_user`) |
| CSRF | Form post without or with a wrong token | 403, nothing saved | As expected |
| Contract | Compare the endpoint table in the tests with `/openapi.json` | Same endpoints; protected endpoints document 401/403/404 | As expected (`test_every_api_route_is_listed`, `test_openapi_documents_*`) |
| Upgrade (manual) | Start the new version with a database from the previous version | Old workouts kept, new tables and columns added | As expected |
| Limitation | Restart the server while signed in | User has to sign in again | Expected with in-memory sessions (see section 11) |

## 9. Security

Login and permissions follow the course's 08A pattern.

| Check | Web pages | REST API |
|---|---|---|
| Passwords | Hashed with `pwdlib` (Argon2). Hashes from the Advanced Programming version (PBKDF2) are still accepted | same |
| Identity | Login form; a new random session id after login (no session fixation) in an HttpOnly, SameSite=Lax cookie; session data stays on the server | `POST /api/auth/token` → opaque bearer token |
| Not signed in | Redirect to `/login` | 401 |
| Role and permission (assigned on the server from the database, [`services/permissions.py`](Advanced_Programming-main/services/permissions.py)) | Checked before the service is called: `workouts:log` and `bodyweight:track` for lifters, `users:manage` for admins; otherwise a 403 page | 403 |
| Second check in the service | `AdminService` checks the admin role again, so the rule holds even if a route forgets it | same |
| Ownership (another user's id) | 404 | 404 |
| CSRF | Hidden token in every POST form, compared with the server-side session; mismatch → 403, nothing saved | Not needed (no cookies) |
| Input validation | Business rules in the services; errors shown in the form (400) | Pydantic (422) and services (400) |
| Output | Jinja2 escapes all values (no HTML injection through names or notes) | JSON |

## 10. Team and contributions

Commit counts do not measure individual effort. Each member can explain the whole application; the "can explain in detail" column names the part each person would present.

| Member | Main contributions | Can explain in detail |
|---|---|---|
| David Streit | Coordination, README and milestone documentation; repository setup, reviews and merges of all PRs. Workout sets in the data model and `WorkoutService` (`models/workout_set.py`); REST API security with bearer tokens, pwdlib hashing and roles (`api/dependencies.py`, `services/permissions.py`, `web/sessions.py`); Jinja2 + Bootstrap frontend with login, CSRF and ownership checks (`web/pages.py`, `web/templates/`, PR 2); weekly overview with muscle heatmap, built-in exercise catalog, bodyweight tracker and `/api/bodyweight` (PR 3); admin area in the web app and `/api/admin` (`/admin` routes, `admin_users.html`, `admin_user.html`, `api/routes/admin.py`, `tests/test_admin_area.py`); documented OpenAPI error responses (`api/responses.py`); final README and ERD | How a page request goes from the session cookie through `browser_user` and the permission check to the service (08A pattern); why pages and API share one service layer; how the admin role is checked twice (route and `AdminService`) |
| Benno Busche | Personal records tracker in the web app and REST API: service validation and errors (`services/workout_service.py`, PR section), `api/routes/personal_records.py`, `api/schemas/personal_records.py`, `/prs` pages in `web/pages.py`, `web/templates/prs.html` and `pr_edit.html`, tests in `tests/test_personal_records.py` | How `POST /prs` travels from the form through the CSRF check and `WorkoutService.save_pr` to the database and back (PRG); why another user's PR answers 404 and not 403; what the CSRF token protects against |
| Tim Freyvogel | REST endpoints for the muscle-group list and the weekly overview (`api/routes/overview.py`, `api/schemas/overview.py`); systematic access and error test suites for API and web (`tests/test_api_access.py`, `tests/test_web_access.py`) | 401 vs 403 vs 404 and why another user's data answers 404; how a bearer token gets from `/api/auth/token` to `current_principal`; table-driven tests with `parametrize` |
| Georg von dem Bussche | Admin role and admin business logic, added on 20 October 2026 for the NiceGUI version (commit `b85398e`): seeded admin account (`db/engine.py`), `is_admin` on `users`, `services/admin_service.py` and its tests (`tests/test_admin.py`), which the web admin area reuses; removal of the old NiceGUI interface and leftovers (PR 6: NiceGUI pages and entry point, duplicate root files, committed session files, `nicegui` dependency, outdated comments and screenshots); original Advanced Programming repository | Why `AdminService` checks the admin role itself and reuses `WorkoutService` / `WeightService` with the target user's id so ownership still applies; how the admin account is seeded once from `ADMIN_USERNAME` / `ADMIN_PASSWORD`; what was removed with NiceGUI and why nothing depended on it |

## 11. Decisions, milestones and known limitations

### Decisions

| Question | Decision | Why |
|---|---|---|
| Which application? | Extend the Gym Progress Tracker from Advanced Programming | Real need in our group, existing data model and services to build on |
| Backend | FastAPI, reusing the SQLAlchemy models and the service layer | Course stack; services could be reused unchanged |
| Frontend | FastAPI + Jinja2 + Bootstrap, server-rendered (NiceGUI removed) | No JS build (only a small inline script in the workout form), works on any phone, same services, matches the 08A security pattern |
| Sets, weight and reps | New `workout_sets` table; weight and reps optional | Our own testing showed that requiring them made quick logging annoying |
| Muscle groups of a workout | Ticked muscle groups plus the muscle groups of the exercises | Keeps "quick leg day" workouts without exercises, and avoids double input |
| Default exercises | One global built-in catalog, hideable per user | No copies per user; users still control their list |
| Two workouts per day | Still one per day | Simple rule; edit the existing workout instead |
| Another user's data | 404, not 403 | Does not reveal that the record exists |
| Login | Server-side session (web) and opaque bearer token (API), both in memory | Course pattern; simple and revocable |
| Admin | Server-assigned role; admins manage users' entries but do not track themselves | Kept from Advanced Programming; shows role-based access next to ownership |
| Database | SQLite | Local reproducibility without a database server |
| Hosting | Not deployed | Optional in the assessment; local reproducibility is required |

### Milestones

| Milestone | What we showed | Evidence |
|---|---|---|
| 1 - Design | Users, scope, workflow table, sketches, sample JSON, possible operations | Sections 1-2, `docs/examples/*-milestone1.json` |
| 2 - Contract and backend | REST API with workouts CRUD, business rules, first tests | Section 6, OpenAPI at `/docs`, tests |
| 3 - Integration | "Log a workout" across the Jinja pages and the services; screenshots | Sections 4 and 7, `docs/screenshots/` |
| 4 - Submission readiness (7 Dec) | Security checks, systematic access tests, setup instructions | Sections 3, 8, 9 |
| Final | Personal records, admin area, documented error responses, this README | All sections |

### Known limitations and next steps

- **Sessions and tokens are in memory.** They are lost on restart, and the app only works as a single process. A shared store (database or Redis) would be needed before running several processes.
- **No login rate limiting.** Repeated wrong passwords are not slowed down. Next step: count failed attempts per username and IP.
- **No HTTPS locally.** For a deployment behind HTTPS, set `COOKIE_SECURE=1`.
- **Fixed number of exercise rows.** The workout form shows 15 rows, one exercise per row with a sets field (more when editing). Adding rows on demand would need a little more JavaScript.
- **No automatic PR detection.** PRs are entered by hand; detecting them from logged sets would be the next feature.
- **The admin API is small.** It lists users and deletes workouts; the other admin actions exist only on the admin pages.

## 12. References and acknowledgements

- **Previous project:** [Gym Progress Tracker (Advanced Programming, FS26)](https://github.com/georgvondembussche/Advanced_Programming), our own earlier work. Data model, services, validation rules and the heatmap are reused and adapted here.
- **Libraries:** FastAPI, Uvicorn, Jinja2, Bootstrap 5.3 (served locally from `web/static/vendor/`, MIT licence), SQLAlchemy, pwdlib (Argon2), python-multipart, pytest, httpx.
- **Course pattern:** login, session, CSRF and permission handling follow the Station Bar security walkthrough (slides 08A).
- **Inspiration:** Strong, Hevy, wger (see section 2).
- **Course material:** Web-based Applications HS26 lecture slides and README templates.
- **AI assistance:** Claude was used to draft parts of this README and the sample JSON from our repository and the course templates, and to help with parts of the code. The team reviewed, tested and adapted the results and can explain them.

Template lineage: the earlier [Pizzeria Reference Project](https://github.com/FHNW-INT/Pizzeria_Reference_Project) organised documentation around analysis, design, implementation, execution and project management. This README follows the HS26 milestone templates.

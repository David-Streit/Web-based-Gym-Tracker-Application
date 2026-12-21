# Presentation outline (recording, max 20 minutes)

The course asks for a recorded group presentation of **at most 20 minutes** that follows the milestones, explains the main design and implementation decisions, demonstrates the application for its users, and reflects on checks and limitations. A general code walkthrough is not wanted. Code is shown for **one selected workflow** only.

Put the recording link in the README ("Submission at a glance") and check that the lecturer can open it.

## Timing at a glance

| # | Part | Minutes | Speaker |
|---|---|---|---|
| 1 | Problem, users and starting point | 2 | [Name] |
| 2 | Milestones and key decisions | 4 | [Name] |
| 3 | Live demo of the results | 6 | [Name] |
| 4 | Selected workflow: log a workout, from form to database | 4 | [Name] |
| 5 | Checks, security and known limitations | 3 | [Name] |
| 6 | Wrap-up and contributions | 1 | [Name] |
| | **Total** | **20** | |

Aim for about 18 minutes to leave a buffer. Every member should speak at least once.

## 1. Problem, users and starting point (2 min)

- Lifters rarely record weight and reps, so they cannot see progress or neglected muscle groups.
- Users: beginner and intermediate recreational lifters; an admin who keeps the data correct.
- Starting point: our NiceGUI desktop app from Advanced Programming (no sets, no API, one process).
- Goal for this module: a web app usable on a phone in the gym, with a documented REST API.

Show: README section 1 (user stories) for a few seconds.

## 2. Milestones and key decisions (4 min)

Walk through the milestones and name one decision per milestone and why we made it.

| Milestone | What to say | Show |
|---|---|---|
| 1 - Design | Workflow "log a workout", sketches, sample JSON. Decided to store sets, weight and reps per workout | Workflow table in README section 1, `docs/examples/` |
| 2 - Backend | FastAPI REST API with full CRUD for workouts, business rules in the services | `/docs` (Swagger) |
| 3 - Integration | Frontend choice: Jinja2 + Bootstrap instead of NiceGUI or a JS framework; pages and API share the same services | Architecture diagram (README section 4) |
| 4 - Readiness | Login per course 08A (sessions, CSRF, roles), systematic access tests | Security table (README section 9) |
| Final | Personal records, admin area, documented error responses | ERD (`docs/diagrams/erd.png`) |

Decisions worth naming: optional weight/reps (from our own testing), muscle groups = ticked + exercise muscles, global exercise catalog hideable per user, 404 instead of 403 for other users' data.

## 3. Live demo of the results (6 min)

Prepare a fresh database and two fictional users before recording. Use the phone view (browser dev tools, about 390 px wide) for at least part of the demo.

1. Register / sign in as a lifter. Point out the navigation that collapses on mobile.
2. **Log a workout** with two exercises and a few sets. Show the saved workout with sets and volume.
3. **Weekly overview**: the workout and the heatmap colours; switch to last week.
4. Try a **second workout on the same day**: the error message and the kept inputs.
5. **Personal records**: save one, show the best-per-exercise cards.
6. **Bodyweight tracker**: add an entry, show the progress bar.
7. Sign in as the **admin**: search the user, delete one entry. Open `/workouts` as admin to show the 403 page.
8. **API independent of the UI**: in `/docs`, authorize as the lifter, call `GET /api/workouts` and see the same workout as JSON. Call it once without a token to show 401.

## 4. Selected workflow: log a workout, from form to database (4 min)

This is the one place where we show code. Follow the trace table in README section 7.

1. **Template** `web/templates/workout_form.html`: the form, the hidden CSRF field.
2. **Route** `web/pages.py` `workout_create`: the `Lifter` dependency (session → account → permission, 403 for admins), `check_csrf`, parsing the rows.
3. **Service** `services/workout_service.py` `log_workout`: the business rules (no future date, one per day, own exercises, ranges) and saving the session, sets and muscles in one transaction.
4. **Same service from the API** `api/routes/workouts.py` `create_workout`: only the input format differs (JSON + bearer token).
5. **Result**: PRG redirect with a flash message, or the form again with the error and inputs kept.

Why this example: it connects every layer, it is the core user need, and it shows why sharing one service between the pages and the API keeps the rules identical.

## 5. Checks, security and known limitations (3 min)

- 307 automated tests. Show `tests/test_api_access.py`: one table of endpoints, checked for 401 / 403 / 404 / 422 / 400, plus a test that fails if a new endpoint is missing from the table or from the OpenAPI error documentation.
- Security per course 08A: Argon2 hashing, server-side session in an HttpOnly cookie, CSRF token on every form, server-assigned roles checked before the service, ownership (404).
- Known limitations (README section 11): in-memory sessions, no login rate limiting, no deployment, fixed number of exercise rows (15), no automatic PR detection. Name one next step for each.

## 6. Wrap-up and contributions (1 min)

- One sentence on the value for the lifter.
- Who did what (README section 10), and that everyone can explain the whole application.

## Recording checklist

- [ ] Fresh database, fictional users only, no real passwords on screen
- [ ] Browser zoom large enough to read; notifications turned off
- [ ] Total length at most 20 minutes
- [ ] Recording uploaded where the lecturer can open it (check with a signed-out or other account)
- [ ] Link added to the README "Submission at a glance" table and committed before Monday, 21 December 2026, 23:55

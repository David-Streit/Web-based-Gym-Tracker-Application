"""One FastAPI application: REST API under /api, server-rendered pages under /.

Start (from Advanced_Programming-main/):  uvicorn api.main:app --reload
Pages: http://127.0.0.1:8000/   API docs: http://127.0.0.1:8000/docs
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from db.engine import init_db
from api.routes import admin, auth, bodyweight, exercises, overview, personal_records, workouts
from web.pages import install_pages


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize the existing database
    init_db()
    yield


app = FastAPI(
    title="Gym Progress Tracker API",
    description=(
        "REST API for tracking workouts and exercises. "
        "Get a token with POST /api/auth/token (or the Authorize button), then call the other endpoints."
    ),
    version="1.1.0",
    lifespan=lifespan,
)


# Register API routes
app.include_router(auth.router)
app.include_router(workouts.router)
app.include_router(exercises.router)
app.include_router(bodyweight.router)
app.include_router(personal_records.router)
app.include_router(overview.muscles_router)
app.include_router(overview.overview_router)
app.include_router(admin.router)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "message": "Gym Tracker API is running",
    }


# Browser pages (Jinja2 + Bootstrap) share the same services as the API
install_pages(app)

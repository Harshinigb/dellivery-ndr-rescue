"""
Production application entry point.

Serves the existing FastAPI application together
with the compiled React frontend.
"""

from pathlib import Path

from fastapi.staticfiles import StaticFiles

from app.main import app


PROJECT_ROOT = Path(
    __file__
).resolve().parents[2]

FRONTEND_DIST = (
    PROJECT_ROOT / "frontend" / "dist"
)


if not (FRONTEND_DIST / "index.html").is_file():

    raise RuntimeError(
        "Frontend production build not found. "
        "Run npm install and npm run build "
        "inside the frontend directory."
    )


app.mount(
    "/",
    StaticFiles(
        directory=str(FRONTEND_DIST),
        html=True
    ),
    name="frontend"
)
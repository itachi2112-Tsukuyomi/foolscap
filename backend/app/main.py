from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from . import routes_auth, routes_documents
from .config import DEMO_MODE, FRONTEND_DIST
from .database import Base, SessionLocal, engine
from .seed import seed_demo_data


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(engine)
    if DEMO_MODE:
        with SessionLocal() as db:
            seed_demo_data(db)
    yield


app = FastAPI(title="Foolscap", lifespan=lifespan)
app.include_router(routes_auth.router)
app.include_router(routes_documents.router)


@app.exception_handler(RequestValidationError)
async def readable_validation_error(_request: Request, error: RequestValidationError):
    """Same shape as every other error: {"detail": "a sentence"}."""
    first = error.errors()[0]
    field = str(first["loc"][-1]).replace("_", " ")
    return JSONResponse({"detail": f"Check the {field}: {first['msg'].lower()}."}, 422)


@app.get("/api/health")
def health() -> dict[str, str]:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.api_route("/api/{_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
def unknown_api_route(_path: str) -> None:
    raise HTTPException(404, "Not found.")


# In production one server handles both the API and the built frontend, so there is
# one URL, one deployment and no cross-origin setup.
if FRONTEND_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{_path:path}")
    def frontend(_path: str) -> FileResponse:
        icon = FRONTEND_DIST / "favicon.svg"
        if _path == "favicon.svg":
            return FileResponse(icon)
        return FileResponse(FRONTEND_DIST / "index.html", headers={"Cache-Control": "no-cache"})

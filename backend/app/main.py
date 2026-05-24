import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.db import init_db
from app.api import sessions, records, search

app = FastAPI(title="D&D Session Notes", version="0.1.0")

app.include_router(sessions.router)
app.include_router(records.router)
app.include_router(search.router)


@app.on_event("startup")
def on_startup():
    init_db()


# Serve frontend static files (built by Vite, copied into /app/static in Docker)
_static_dir = os.path.join(os.path.dirname(__file__), "..", "static")
if os.path.isdir(_static_dir):
    app.mount("/assets", StaticFiles(directory=os.path.join(_static_dir, "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        """Serve the SPA index.html for all non-API routes."""
        index = os.path.join(_static_dir, "index.html")
        if os.path.exists(index):
            return FileResponse(index)
        return {"detail": "Frontend not built yet"}

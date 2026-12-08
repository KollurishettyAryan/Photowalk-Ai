import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes.admin import router as admin_router
from routes.agents import router as agents_router
from routes.auth import router as auth_router
from routes.bookings import router as bookings_router
from routes.events import router as events_router
from routes.hosts import router as hosts_router
from routes.pictures import router as pictures_router
from routes.uploads import router as uploads_router

app = FastAPI(title="PhotoWalk AI API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("FRONTEND_ORIGIN", "http://localhost:8011").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(admin_router)
app.include_router(agents_router)
app.include_router(auth_router)
app.include_router(bookings_router)
app.include_router(events_router)
app.include_router(hosts_router)
app.include_router(pictures_router)
app.include_router(uploads_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "photowalk-ai-api"}

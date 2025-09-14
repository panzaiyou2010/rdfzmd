from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from .core.config import get_settings
from .api.routes import auth, users
from .api import deps
from .core.database import engine, Base
import asyncio

settings = get_settings()

app = FastAPI(title=settings.app_name)

# CORS
if settings.backend_cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.backend_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

@app.on_event("startup")
async def on_startup():
    # create tables for initial demo (replace with Alembic in production)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    response = await call_next(request)
    return response

# Routers
app.include_router(auth.router)
app.include_router(users.router)

@app.get("/health")
async def health():
    return {"status": "ok"}

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.attachments import router as attachments_router
from app.api.auth_routes import router as auth_router
from app.api.employees import router as employees_router
from app.api.incidents import router as incidents_router


@asynccontextmanager
async def lifespan(_app):
    logging.getLogger("uvicorn.access").disabled = True
    yield


app = FastAPI(title="СЖИ", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(employees_router)
app.include_router(incidents_router)
app.include_router(attachments_router)
app.mount("/", StaticFiles(directory="static", html=True), name="static")
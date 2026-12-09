import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.adapters.email_adapter import HttpEmailAdapter
from app.api.routes import router
from app.database import Base, SessionLocal, engine
from app.repositories.data_access import ConflictError, DataAccessRepository, NotFoundError
from app.repositories.file_storage import FileValidationError
from app.services.access_admin import AccessAdminService, AuthenticationError, ValidationError
from app.services.lost_reports import AuthorizationError
from app.services.notification_worker import NotificationWorker

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        AccessAdminService(DataAccessRepository(db)).seed_defaults()
    finally:
        db.close()

    stop_event = asyncio.Event()
    worker = NotificationWorker(SessionLocal, HttpEmailAdapter())
    worker_task = asyncio.create_task(worker.run_forever(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        await worker_task


app = FastAPI(title="Airport Lost Baggage & Lost Property Management System", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(FileValidationError)
@app.exception_handler(ValidationError)
@app.exception_handler(ValueError)
async def handle_validation(_: Request, exc: Exception):
    return JSONResponse(status_code=400, content={"error_code": "VALIDATION_ERROR", "detail": str(exc)})


@app.exception_handler(AuthenticationError)
async def handle_unauthenticated(_: Request, exc: Exception):
    return JSONResponse(status_code=401, content={"error_code": "UNAUTHENTICATED", "detail": str(exc)})


@app.exception_handler(AuthorizationError)
async def handle_forbidden(_: Request, exc: Exception):
    return JSONResponse(status_code=403, content={"error_code": "FORBIDDEN_RESOURCE", "detail": str(exc)})


@app.exception_handler(NotFoundError)
async def handle_not_found(_: Request, exc: Exception):
    return JSONResponse(status_code=404, content={"error_code": "RESOURCE_NOT_FOUND", "detail": str(exc)})


@app.exception_handler(ConflictError)
async def handle_conflict(_: Request, exc: Exception):
    return JSONResponse(status_code=409, content={"error_code": "CONFLICT_ALREADY_ALLOCATED", "detail": str(exc)})


app.include_router(router)
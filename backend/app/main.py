import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.config import settings
from app.conversation_service import initialize_service

from app.routes.eval import router as eval_router
from app.routes.ops import router as ops_router
from app.routes.ops_actions import router as ops_actions_router
from app.routes.chat import router as chat_router

from app.background_tasks import (
    start_background_tasks,
    stop_background_tasks,
    WORKER_STATUS
)


@asynccontextmanager
async def lifespan(app: FastAPI):

    initialize_service()

    tasks = start_background_tasks()

    try:

        yield

    finally:

        await stop_background_tasks(tasks)


app = FastAPI(
    title="Dellivery NDR Rescue",
    description="AI-powered failed delivery rescue platform",
    version="1.0.0",
    lifespan=lifespan
)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request,
    exc: RequestValidationError
):

    return JSONResponse(
        status_code=422,
        content={"detail": "Invalid request data"}
    )


@app.get("/api/health")
async def health():

    return {
        "status": "ok",
        "service": "dellivery-ndr-rescue",
        "milestone": "integrated-agent",
        "eval_enabled": settings.eval_enabled,

        "llm_enabled": os.getenv(
            "LLM_ENABLED", "false"
        ).lower() == "true",

        "llm_configured": bool(
            os.getenv("GROQ_API_KEY")
        ),
        "tms_adapter_configured": bool(
            os.getenv("TMS_API_KEY")
        ),
        "background_enabled": (
            os.getenv(
                "BACKGROUND_ENABLED", "false"
            ).lower() == "true"
        ),
        "worker_status": WORKER_STATUS
    }


if settings.eval_enabled:

    app.include_router(eval_router)


app.include_router(ops_router)
app.include_router(ops_actions_router)
app.include_router(chat_router)

from app.routes.analytics import router as analytics_router

app.include_router(analytics_router)

from app.routes.demo import router as demo_router

app.include_router(demo_router)

from app.security_headers import install_security_headers

install_security_headers(app)

from app.routes.voice import router as voice_router

app.include_router(voice_router)

from app.voice_messages import router as voice_webhook_router

app.include_router(voice_webhook_router)

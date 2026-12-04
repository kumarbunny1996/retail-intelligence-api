from app.config import get_settings

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from google import genai

from app.gemini_client import create_gemini_client
from app.schemas import (
    ErrorResponse,
    RetailQuery,
    RetailResponse,
    ValidationIssue,
)
from app.services import (
    GeminiServiceError,
    process_retail_query,
)
from app.logging_config import configure_logging


configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()

    client = create_gemini_client(
        settings.gemini_api_key.get_secret_value()
    )

    app.state.settings = settings
    app.state.gemini_client = client

    try:
        yield
    finally:
        await client.aclose()

app = FastAPI(
    title="Retail Intelligence API",
    description="An AI-powered API for retail operations queries.",
    version="0.3.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
):
    errors = [
        ValidationIssue(
            location=list(error["loc"]),
            message=error["msg"],
            code=error["type"],
        )
        for error in exc.errors()
    ]

    response = ErrorResponse(
        message="Request validation failed.",
        errors=errors,
    )

    return JSONResponse(
        status_code=422,
        content=response.model_dump(mode="json"),
    )


@app.exception_handler(GeminiServiceError)
async def gemini_exception_handler(
    request: Request,
    exc: GeminiServiceError,
):
    response = ErrorResponse(
        message=exc.message,
        errors=[],
    )

    return JSONResponse(
        status_code=exc.status_code,
        content=response.model_dump(mode="json"),
    )


@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.get("/health/live")
def liveness_check():
    return {
        "status": "alive"
    }


@app.get("/health/ready")
def readiness_check(request: Request):
    client = getattr(
        request.app.state,
        "gemini_client",
        None,
    )

    settings = getattr(
        request.app.state,
        "settings",
        None,
    )

    if client is None or settings is None:
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "reason": "Application dependencies are not initialized.",
            },
        )

    return {
        "status": "ready",
        "model": settings.gemini_model,
    }


@app.post(
    "/retail/query",
    response_model=RetailResponse,
    responses={
        422: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        504: {"model": ErrorResponse},
    },
)
async def retail_query(
    payload: RetailQuery,
    request: Request,
) -> RetailResponse:

    client = request.app.state.gemini_client

    if client is None:
        raise GeminiServiceError(
            "Gemini API key is not configured.",
            status_code=503,
        )

    return await process_retail_query(
        request=payload,
        client=client,
         model_name=request.app.state.settings.gemini_model,
    timeout_seconds=request.app.state.settings.gemini_timeout,
    )
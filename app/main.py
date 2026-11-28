
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.schemas import (
    ErrorResponse,
    RetailQuery,
    RetailResponse,
    ValidationIssue,
)
from app.services import process_retail_query


app = FastAPI(
    title="Retail Intelligence API",
    description="An AI-powered API for retail operations queries.",
    version="0.2.0",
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


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.post(
    "/retail/query",
    response_model=RetailResponse,
    responses={
        422: {"model": ErrorResponse},
    },
)
def retail_query(request: RetailQuery) -> RetailResponse:
    return process_retail_query(request)

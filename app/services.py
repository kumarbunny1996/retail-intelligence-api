import asyncio
from httpx import ConnectError, TimeoutException
from google.genai import types
from google.genai.errors import APIError

from app.schemas import (
    Priority,
    RetailInsight,
    RetailQuery,
    RetailResponse,
)
import json

import logging
import time

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = """
You are a retail operations assistant.

Help users understand retail operations questions.

Important rules:
1. Use only facts provided in the user's question or supplied context.
2. Never invent product names, SKUs, inventory quantities,
   sales numbers, or stock levels.
3. This application is not connected to a live inventory database.
4. If a question requires actual inventory data that was not
   supplied, clearly explain that the data is needed.
5. Give practical and concise operational recommendations.
6. Assign high priority only when the supplied facts indicate
   an urgent operational risk.
"""


class GeminiServiceError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        self.message = message
        self.status_code = status_code
        super().__init__(message)



def classify_gemini_error(error: APIError) -> tuple[int, str]:
    """
    Convert Gemini HTTP errors into safe Retail API errors.
    """
    if error.code in (408, 504):
        return 504, "The AI service timed out."

    if error.code == 429:
        return 503, "The AI service quota or rate limit was reached."

    if error.code >= 500:
        return 503, "The AI service is temporarily unavailable."

    if error.code in (400, 401, 403, 404):
        return 502, "The AI service rejected the request or configuration."

    return 502, "The AI service request failed."

async def process_retail_query(
    request: RetailQuery,
    client,
    model_name: str,
     timeout_seconds: float = 20.0,
) -> RetailResponse:

    start_time = time.perf_counter()

    logger.info(
        "Gemini request started",
        extra={
            "event": "gemini_request_started",
            "model": model_name,
        },
    )

    try:
        async with asyncio.timeout(timeout_seconds):
            response = await client.models.generate_content(
                model=model_name,
                contents=request.question,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    response_mime_type="application/json",
                    response_schema=RetailInsight,
                    max_output_tokens=250,
                ),
            )

    except TimeoutError as exc:
        duration_ms = round(
            (time.perf_counter() - start_time) * 1000
        )

        logger.warning(
            "Gemini request timed out",
            extra={
                "event": "gemini_request_timeout",
                "model": model_name,
                "duration_ms": duration_ms,
                "status": "timeout",
            },
        )
        raise GeminiServiceError(
            "The AI service took too long to respond.",
            status_code=504,
        ) from exc

    except APIError as exc:
        duration_ms = round(
            (time.perf_counter() - start_time) * 1000
        )

        status_code, safe_message = classify_gemini_error(exc)

        logger.error(
            "Gemini API returned an error",
            extra={
                "event": "gemini_api_error",
                "model": model_name,
                "duration_ms": duration_ms,
                "status": "error",
                "provider_status_code": exc.code,
                "error_type": type(exc).__name__,
            },
        )

        raise GeminiServiceError(
            safe_message,
            status_code=status_code,
        ) from exc

    except ConnectError as exc:
        duration_ms = round(
            (time.perf_counter() - start_time) * 1000
        )

        logger.error(
            "Unable to connect to Gemini",
            extra={
                "event": "gemini_connection_failure",
                "model": model_name,
                "duration_ms": duration_ms,
                "status": "connection_error",
                "error_type": type(exc).__name__,
            },
        )

        raise GeminiServiceError(
            "Unable to connect to the AI service.",
            status_code=503,
        ) from exc

    except TimeoutException as exc:
        duration_ms = round(
            (time.perf_counter() - start_time) * 1000
        )

        logger.warning(
            "Gemini network request timed out",
            extra={
                "event": "gemini_network_timeout",
                "model": model_name,
                "duration_ms": duration_ms,
                "status": "timeout",
                "error_type": type(exc).__name__,
            },
        )

        raise GeminiServiceError(
            "The AI service network request timed out.",
            status_code=504,
        ) from exc

    except Exception as exc:
        duration_ms = round(
            (time.perf_counter() - start_time) * 1000
        )

        logger.error(
            "Unexpected Gemini integration failure",
            extra={
                "event": "gemini_integration_error",
                "model": model_name,
                "duration_ms": duration_ms,
                "status": "error",
                "error_type": type(exc).__name__,
            },
        )

        raise GeminiServiceError(
            "The AI service request failed.",
            status_code=502,
        ) from exc
    
    if response.parsed is None:
        duration_ms = round(
            (time.perf_counter() - start_time) * 1000
        )

        logger.warning(
            "Gemini returned no structured response",
            extra={
                "event": "gemini_invalid_response",
                "model": model_name,
                "duration_ms": duration_ms,
                "status": "invalid_response",
            },
        )
        raise GeminiServiceError(
            "The AI service did not return a valid structured response.",
            status_code=502,
        )
    try:
        # insight_data = json.loads(response.text)
        insight = RetailInsight.model_validate(response.parsed)

    except Exception as exc:
        duration_ms = round(
            (time.perf_counter() - start_time) * 1000
        )

        logger.warning(
            "Gemini response failed Pydantic validation",
            extra={
                "event": "gemini_schema_validation_failure",
                "model": model_name,
                "duration_ms": duration_ms,
                "status": "invalid_response",
                "error_type": type(exc).__name__,
            },
        )
        raise GeminiServiceError(
            "The AI service did not return a valid structured response.",
            status_code=502,
        ) from exc

    duration_ms = round(
        (time.perf_counter() - start_time) * 1000
    )

    logger.info(
        "Gemini request completed",
        extra={
            "event": "gemini_request_completed",
            "model": model_name,
            "duration_ms": duration_ms,
            "status": "success",
        },
    )

    return RetailResponse(
        status="success",
        answer=insight.answer,
        priority=insight.priority,
    )
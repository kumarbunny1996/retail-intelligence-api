
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.schemas import Priority, RetailInsight
from app.services import (
    GeminiServiceError,
    process_retail_query,
)
from app.schemas import RetailQuery
from google.genai.errors import APIError
from app.services import classify_gemini_error
from httpx import ConnectError, TimeoutException


def create_mock_client(parsed_response=None, side_effect=None):
    generate_content = AsyncMock(
        return_value=SimpleNamespace(parsed=parsed_response),
        side_effect=side_effect,
    )

    client = SimpleNamespace(
        models=SimpleNamespace(
            generate_content=generate_content
        )
    )

    return client


def test_gemini_successful_response():
    insight = RetailInsight(
        answer="Review inventory levels and reorder products below their thresholds.",
        priority=Priority.MEDIUM,
    )

    client = create_mock_client(parsed_response=insight)

    result = asyncio.run(
        process_retail_query(
            request=RetailQuery(
                question="How should I manage low inventory?"
            ),
            client=client,
            model_name="gemini-3.5-flash-lite",
        )
    )

    assert result.status == "success"
    assert result.answer == insight.answer
    assert result.priority == Priority.MEDIUM

    client.models.generate_content.assert_awaited_once()


def test_gemini_timeout():
    client = create_mock_client(
        side_effect=TimeoutError()
    )

    with pytest.raises(GeminiServiceError) as exc_info:
        asyncio.run(
            process_retail_query(
                request=RetailQuery(
                    question="How should I manage low inventory?"
                ),
                client=client,
                model_name="gemini-3.5-flash-lite",
            )
        )

    assert exc_info.value.status_code == 504
    assert "too long" in exc_info.value.message


def test_gemini_provider_failure():
    client = create_mock_client(
        side_effect=RuntimeError("Simulated provider failure")
    )

    with pytest.raises(GeminiServiceError) as exc_info:
        asyncio.run(
            process_retail_query(
                request=RetailQuery(
                    question="How should I manage low inventory?"
                ),
                client=client,
                model_name="gemini-3.5-flash-lite",
            )
        )

    assert exc_info.value.status_code == 502


def test_gemini_invalid_structured_response():
    client = create_mock_client(parsed_response=None)

    with pytest.raises(GeminiServiceError) as exc_info:
        asyncio.run(
            process_retail_query(
                request=RetailQuery(
                    question="How should I manage low inventory?"
                ),
                client=client,
                model_name="gemini-3.5-flash-lite",
            )
        )

    assert exc_info.value.status_code == 502


@pytest.mark.parametrize(
    "provider_code, expected_status",
    [
        (400, 502),
        (401, 502),
        (403, 502),
        (404, 502),
        (408, 504),
        (429, 503),
        (500, 503),
        (503, 503),
        (504, 504),
    ],
)
def test_gemini_error_classification(
    provider_code,
    expected_status,
):
    error = APIError(
        provider_code,
        {
            "error": {
                "code": provider_code,
                "message": "Simulated Gemini error",
                "status": "TEST_ERROR",
            }
        },
    )

    status_code, message = classify_gemini_error(error)

    assert status_code == expected_status
    assert message


def test_gemini_rate_limit_becomes_service_unavailable():
    error = APIError(
        429,
        {
            "error": {
                "code": 429,
                "message": "Quota exceeded",
                "status": "RESOURCE_EXHAUSTED",
            }
        },
    )

    client = create_mock_client(side_effect=error)

    with pytest.raises(GeminiServiceError) as exc_info:
        asyncio.run(
            process_retail_query(
                request=RetailQuery(
                    question="How should I manage low inventory?"
                ),
                client=client,
                model_name="gemini-3.5-flash-lite",
            )
        )

    assert exc_info.value.status_code == 503
    assert "quota or rate limit" in exc_info.value.message

def test_gemini_connection_error():
    client = create_mock_client(
        side_effect=ConnectError("Connection failed")
    )

    with pytest.raises(GeminiServiceError) as exc_info:
        asyncio.run(
            process_retail_query(
                request=RetailQuery(
                    question="How should I manage low inventory?"
                ),
                client=client,
                model_name="gemini-3.5-flash-lite",
            )
        )

    assert exc_info.value.status_code == 503


def test_gemini_network_timeout():
    client = create_mock_client(
        side_effect=TimeoutException("Network timeout")
    )

    with pytest.raises(GeminiServiceError) as exc_info:
        asyncio.run(
            process_retail_query(
                request=RetailQuery(
                    question="How should I manage low inventory?"
                ),
                client=client,
                model_name="gemini-3.5-flash-lite",
            )
        )

    assert exc_info.value.status_code == 504

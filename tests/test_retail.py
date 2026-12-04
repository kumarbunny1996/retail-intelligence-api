
import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.schemas import Priority, RetailResponse


client = TestClient(app)


def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}

def test_retail_query_success(monkeypatch):
    app.state.gemini_client = object()
    app.state.settings = SimpleNamespace(
        gemini_model="gemini-3.5-flash-lite",
        gemini_timeout=20.0
    )

    expected_response = RetailResponse(
        status="success",
        answer="Review products below their reorder thresholds.",
        priority=Priority.HIGH,
    )

    mock_service = AsyncMock(
        return_value=expected_response
    )

    monkeypatch.setattr(
        "app.main.process_retail_query",
        mock_service,
    )

    response = client.post(
        "/retail/query",
        json={
            "question": "Which products have low stock?"
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["answer"] == expected_response.answer
    assert response.json()["priority"] == "high"

    mock_service.assert_awaited_once()
def test_short_question_returns_structured_error():
    response = client.post(
        "/retail/query",
        json={"question": "Hi"},
    )

    assert response.status_code == 422

    data = response.json()

    assert data["status"] == "error"
    assert data["message"] == "Request validation failed."
    assert len(data["errors"]) > 0


def test_missing_question_returns_422():
    response = client.post(
        "/retail/query",
        json={},
    )

    assert response.status_code == 422
    assert response.json()["status"] == "error"


def test_numeric_question_is_rejected():
    response = client.post(
        "/retail/query",
        json={"question": 12345},
    )

    assert response.status_code == 422


def test_unknown_request_field_is_rejected():
    response = client.post(
        "/retail/query",
        json={
            "question": "Which products have low stock?",
            "unexpected": "value",
        },
    )

    assert response.status_code == 422


def test_question_over_500_characters_is_rejected():
    response = client.post(
        "/retail/query",
        json={"question": "A" * 501},
    )

    assert response.status_code == 422


def test_whitespace_only_question_is_rejected():
    response = client.post(
        "/retail/query",
        json={"question": "     "},
    )

    assert response.status_code == 422


def test_invalid_priority_is_rejected():
    with pytest.raises(ValidationError):
        RetailResponse(
            status="success",
            answer="Replenishment required.",
            priority="urgent",
        )


def test_valid_priority_enum():
    response = RetailResponse(
        status="success",
        answer="Replenishment required.",
        priority=Priority.HIGH,
    )

    assert response.priority == Priority.HIGH
    assert response.model_dump()["priority"] == "high"

def test_liveness_check():
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_readiness_check():
    app.state.gemini_client = object()
    app.state.settings = SimpleNamespace(
        gemini_model="gemini-3.5-flash-lite",
        gemini_timeout=20.0,
    )

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["model"] == "gemini-3.5-flash-lite"


def test_readiness_fails_without_dependencies():
    app.state.gemini_client = None
    app.state.settings = None

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"

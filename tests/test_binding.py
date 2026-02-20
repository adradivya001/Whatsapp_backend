"""
tests/test_binding.py
=====================
Tests for the binding/ layer ONLY.

Strategy
--------
- Use FastAPI's TestClient (synchronous wrapper around httpx).
- Mock `BackendClient` so no real backend server is needed.
- Each test covers one route and verifies:
    1. HTTP status code
    2. Response JSON shape

Run with:
    pytest tests/test_binding.py -v
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient

# ── Import the binding app ──────────────────────────────────────────────────
from binding.main import app

client = TestClient(app)


# ═══════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════

def make_mock_client(**method_returns):
    """
    Build a MagicMock that behaves like BackendClient.
    Each key in method_returns is a method name; value is what it returns.
    """
    mock = MagicMock()
    for method_name, return_value in method_returns.items():
        setattr(mock, method_name, AsyncMock(return_value=return_value))
    return mock


# ═══════════════════════════════════════════════════════════════════════════
# 1. Health Check — GET /
# ═══════════════════════════════════════════════════════════════════════════

def test_health_check():
    """GET / should return 200 with a working message."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Sakhi API working!"}


# ═══════════════════════════════════════════════════════════════════════════
# 2. Chat — POST /sakhi/chat
# ═══════════════════════════════════════════════════════════════════════════

def test_sakhi_chat_success():
    """POST /sakhi/chat should forward to backend and return its response."""
    fake_response = {"reply": "Hello from backend!", "language": "en"}

    mock_client = make_mock_client(chat=fake_response)

    with patch("binding.controllers.chat_controller.backend_client", mock_client):
        response = client.post(
            "/sakhi/chat",
            json={"message": "Hi Sakhi", "phone_number": "9999999999", "language": "en"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["reply"] == "Hello from backend!"
    assert data["language"] == "en"


def test_sakhi_chat_missing_message():
    """POST /sakhi/chat without required 'message' field should return 422."""
    response = client.post("/sakhi/chat", json={"phone_number": "9999999999"})
    assert response.status_code == 422  # Pydantic validation error


def test_sakhi_chat_backend_error():
    """POST /sakhi/chat should return 500 if backend raises an exception."""
    mock_client = MagicMock()
    mock_client.chat = AsyncMock(side_effect=Exception("Backend down"))

    with patch("binding.controllers.chat_controller.backend_client", mock_client):
        response = client.post(
            "/sakhi/chat",
            json={"message": "Hi", "language": "en"},
        )

    assert response.status_code == 500
    assert "Backend communication error" in response.json()["detail"]


# ═══════════════════════════════════════════════════════════════════════════
# 3. User Register — POST /user/register
# ═══════════════════════════════════════════════════════════════════════════

def test_user_register_success():
    """POST /user/register should forward and return backend response."""
    fake_response = {"user_id": "abc123", "status": "registered"}

    mock_client = make_mock_client(register=fake_response)

    with patch("binding.controllers.user_controller.backend_client", mock_client):
        response = client.post(
            "/user/register",
            json={
                "name": "Test User",
                "email": "test@example.com",
                "password": "secret123",
                "phone_number": "9999999999",
            },
        )

    assert response.status_code == 200
    assert response.json()["user_id"] == "abc123"


def test_user_register_missing_fields():
    """POST /user/register without required fields should return 422."""
    response = client.post("/user/register", json={"name": "Only Name"})
    assert response.status_code == 422


# ═══════════════════════════════════════════════════════════════════════════
# 4. User Login — POST /user/login
# ═══════════════════════════════════════════════════════════════════════════

def test_user_login_success():
    """POST /user/login should return a token from backend."""
    fake_response = {"token": "jwt-token-xyz", "user_id": "abc123"}

    mock_client = make_mock_client(login=fake_response)

    with patch("binding.controllers.user_controller.backend_client", mock_client):
        response = client.post(
            "/user/login",
            json={"email": "test@example.com", "password": "secret123"},
        )

    assert response.status_code == 200
    assert response.json()["token"] == "jwt-token-xyz"


def test_user_login_missing_password():
    """POST /user/login without password should return 422."""
    response = client.post("/user/login", json={"email": "test@example.com"})
    assert response.status_code == 422


# ═══════════════════════════════════════════════════════════════════════════
# 5. User Relation — POST /user/relation
# ═══════════════════════════════════════════════════════════════════════════

def test_user_relation_success():
    """POST /user/relation should update relation and return backend response."""
    fake_response = {"status": "updated", "relation": "mother"}

    mock_client = make_mock_client(update_relation=fake_response)

    with patch("binding.controllers.user_controller.backend_client", mock_client):
        response = client.post(
            "/user/relation",
            json={"user_id": "abc123", "relation": "mother"},
        )

    assert response.status_code == 200
    assert response.json()["relation"] == "mother"


# ═══════════════════════════════════════════════════════════════════════════
# 6. Preferred Language — POST /user/preferred-language
# ═══════════════════════════════════════════════════════════════════════════

def test_user_preferred_language_success():
    """POST /user/preferred-language should update language and return response."""
    fake_response = {"status": "updated", "preferred_language": "te"}

    mock_client = make_mock_client(update_preferred_language=fake_response)

    with patch("binding.controllers.user_controller.backend_client", mock_client):
        response = client.post(
            "/user/preferred-language",
            json={"user_id": "abc123", "preferred_language": "te"},
        )

    assert response.status_code == 200
    assert response.json()["preferred_language"] == "te"


# ═══════════════════════════════════════════════════════════════════════════
# 7. User Answers — POST /user/answers
# ═══════════════════════════════════════════════════════════════════════════

def test_user_answers_success():
    """POST /user/answers should save answers and return backend response."""
    fake_response = {"status": "saved", "count": 2}

    mock_client = make_mock_client(save_answers=fake_response)

    with patch("binding.controllers.answers_controller.backend_client", mock_client):
        response = client.post(
            "/user/answers",
            json={
                "user_id": "abc123",
                "answers": [
                    {"question_key": "q1", "selected_options": ["option_a"]},
                    {"question_key": "q2", "selected_options": ["option_b", "option_c"]},
                ],
            },
        )

    assert response.status_code == 200
    assert response.json()["count"] == 2


def test_user_answers_missing_user_id():
    """POST /user/answers without user_id should return 422."""
    response = client.post(
        "/user/answers",
        json={"answers": [{"question_key": "q1", "selected_options": ["a"]}]},
    )
    assert response.status_code == 422


def test_user_answers_backend_error():
    """POST /user/answers should return 500 if backend raises an exception."""
    mock_client = MagicMock()
    mock_client.save_answers = AsyncMock(side_effect=Exception("DB error"))

    with patch("binding.controllers.answers_controller.backend_client", mock_client):
        response = client.post(
            "/user/answers",
            json={
                "user_id": "abc123",
                "answers": [{"question_key": "q1", "selected_options": ["a"]}],
            },
        )

    assert response.status_code == 500
    assert "Backend communication error" in response.json()["detail"]

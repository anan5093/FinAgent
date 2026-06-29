"""Authentication flow tests."""

from unittest.mock import MagicMock
import pytest
from httpx import AsyncClient

from app.auth.service import AuthService


@pytest.mark.asyncio
async def test_register_validation(client: AsyncClient):
    """Test registration input validation constraints."""
    # Test weak password (no uppercase)
    response = await client.post(
        "/auth/register",
        json={"email": "test@example.com", "password": "weakpassword1", "name": "Test User"},
    )
    assert response.status_code == 422
    assert "uppercase" in response.text

    # Test weak password (no digit)
    response = await client.post(
        "/auth/register",
        json={"email": "test@example.com", "password": "WeakPassword", "name": "Test User"},
    )
    assert response.status_code == 422
    assert "digit" in response.text

    # Test invalid email format
    response = await client.post(
        "/auth/register",
        json={"email": "not-an-email", "password": "Strong123Password", "name": "Test User"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_success(client: AsyncClient, mock_db):
    """Test successful user registration."""
    # Mock database to return none (email not taken) and then return new user row
    mock_result_email_check = MagicMock()
    mock_result_email_check.mappings.return_value.first.return_value = None

    mock_result_create = MagicMock()
    mock_result_create.mappings.return_value.first.return_value = {
        "id": "11111111-2222-3333-4444-555555555555",
        "email": "register@example.com",
        "name": "New User",
        "role": "analyst",
        "is_active": True,
        "created_at": "2025-01-01T00:00:00Z",
        "last_login": None,
    }

    # Sequence database responses
    mock_db.execute.side_effect = [mock_result_email_check, mock_result_create]

    response = await client.post(
        "/auth/register",
        json={"email": "register@example.com", "password": "StrongPassword1", "name": "New User"},
    )

    assert response.status_code == 201
    data = response.json()
    assert "user" in data
    assert data["user"]["email"] == "register@example.com"
    assert data["message"] == "User registered successfully"


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, mock_db, test_settings):
    """Test successful user login."""
    # Hash test password
    password_hash = AuthService.hash_password("LoginPassword1")

    # Mock DB response for user lookup
    mock_result = MagicMock()
    mock_result.mappings.return_value.first.return_value = {
        "id": "11111111-2222-3333-4444-555555555555",
        "email": "login@example.com",
        "name": "Login User",
        "role": "analyst",
        "password_hash": password_hash,
        "is_active": True,
        "created_at": "2025-01-01T00:00:00",
        "last_login": None,
    }
    
    mock_db.execute.side_effect = [mock_result, MagicMock()] # User query, then update_last_login

    response = await client.post(
        "/auth/login",
        data={"username": "login@example.com", "password": "LoginPassword1"},
    )

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"

import pytest


def test_get_current_user(client, auth_headers, test_user):
    """Test getting current user profile"""
    response = client.get("/api/v1/users/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == test_user.email
    assert data["full_name"] == test_user.full_name
    assert "id" in data


def test_get_current_user_unauthorized(client):
    """Test getting user profile without authentication"""
    response = client.get("/api/v1/users/me")
    assert response.status_code == 403


def test_update_user_profile(client, auth_headers, test_user):
    """Test updating user profile"""
    response = client.patch(
        "/api/v1/users/me",
        headers=auth_headers,
        json={"full_name": "Updated Name"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["full_name"] == "Updated Name"


def test_update_user_email(client, auth_headers):
    """Test updating user email"""
    response = client.patch(
        "/api/v1/users/me",
        headers=auth_headers,
        json={"email": "newemail@example.com"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "newemail@example.com"


def test_update_user_duplicate_email(client, auth_headers, second_user):
    """Test updating email to an existing one"""
    response = client.patch(
        "/api/v1/users/me",
        headers=auth_headers,
        json={"email": second_user.email}
    )
    assert response.status_code == 400
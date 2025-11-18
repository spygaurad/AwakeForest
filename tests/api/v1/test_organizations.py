import pytest


def test_create_organization(client, auth_headers):
    """Test creating an organization"""
    response = client.post(
        "/api/v1/organizations",
        headers=auth_headers,
        json={"name": "New Organization"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "New Organization"
    assert "id" in data


def test_list_organizations(client, auth_headers, test_organization):
    """Test listing user's organizations"""
    response = client.get("/api/v1/organizations", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert data[0]["name"] == test_organization.name


def test_get_organization(client, auth_headers, test_organization):
    """Test getting organization by ID"""
    response = client.get(
        f"/api/v1/organizations/{test_organization.id}",
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(test_organization.id)
    assert data["name"] == test_organization.name


def test_get_organization_unauthorized(client, test_organization):
    """Test getting organization without auth"""
    response = client.get(f"/api/v1/organizations/{test_organization.id}")
    assert response.status_code == 403


def test_update_organization(client, auth_headers, test_organization):
    """Test updating organization"""
    response = client.patch(
        f"/api/v1/organizations/{test_organization.id}",
        headers=auth_headers,
        json={"name": "Updated Org Name"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated Org Name"


def test_add_member_to_organization(client, auth_headers, test_organization, second_user):
    """Test adding a member to organization"""
    response = client.post(
        f"/api/v1/organizations/{test_organization.id}/members",
        headers=auth_headers,
        json={
            "user_id": str(second_user.id),
            "role": "member"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["user_id"] == str(second_user.id)
    assert data["role"] == "member"


def test_list_organization_members(client, auth_headers, test_organization):
    """Test listing organization members"""
    response = client.get(
        f"/api/v1/organizations/{test_organization.id}/members",
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
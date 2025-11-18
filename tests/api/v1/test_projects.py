import pytest
from app.models.project import Project


@pytest.fixture
def test_project(db, test_user, test_organization):
    """Create a test project"""
    project = Project(
        name="Test Project",
        description="Test project description",
        organization_id=test_organization.id,
        created_by=test_user.id
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def test_create_project(client, auth_headers, test_organization):
    """Test creating a project"""
    response = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={
            "name": "New Project",
            "description": "Project description",
            "organization_id": str(test_organization.id)
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "New Project"
    assert data["organization_id"] == str(test_organization.id)


def test_list_projects(client, auth_headers, test_project):
    """Test listing projects"""
    response = client.get("/api/v1/projects", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1


def test_list_projects_by_organization(client, auth_headers, test_project, test_organization):
    """Test listing projects filtered by organization"""
    response = client.get(
        f"/api/v1/projects?organization_id={test_organization.id}",
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert all(p["organization_id"] == str(test_organization.id) for p in data)


def test_get_project(client, auth_headers, test_project):
    """Test getting project by ID"""
    response = client.get(
        f"/api/v1/projects/{test_project.id}",
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(test_project.id)
    assert data["name"] == test_project.name


def test_update_project(client, auth_headers, test_project):
    """Test updating project"""
    response = client.patch(
        f"/api/v1/projects/{test_project.id}",
        headers=auth_headers,
        json={"name": "Updated Project Name"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated Project Name"


def test_delete_project(client, auth_headers, test_project):
    """Test deleting project"""
    response = client.delete(
        f"/api/v1/projects/{test_project.id}",
        headers=auth_headers
    )
    assert response.status_code == 200
    assert "deleted successfully" in response.json()["message"]
import pytest
from app.models.dataset import Dataset, DatasetStatus


@pytest.fixture
def test_dataset(db, test_user, test_organization):
    """Create a test dataset"""
    dataset = Dataset(
        name="Test Dataset",
        description="Test dataset description",
        storage_path="test-org/test-dataset/",
        status=DatasetStatus.READY,
        organization_id=test_organization.id,
        uploaded_by=test_user.id
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return dataset


def test_create_dataset(client, auth_headers, test_organization):
    """Test creating a dataset"""
    response = client.post(
        "/api/v1/datasets",
        headers=auth_headers,
        json={
            "name": "New Dataset",
            "description": "Dataset description",
            "organization_id": str(test_organization.id)
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "New Dataset"
    assert data["status"] == "pending"


def test_list_datasets(client, auth_headers, test_dataset):
    """Test listing datasets"""
    response = client.get("/api/v1/datasets", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1


def test_list_datasets_by_organization(client, auth_headers, test_dataset, test_organization):
    """Test listing datasets filtered by organization"""
    response = client.get(
        f"/api/v1/datasets?organization_id={test_organization.id}",
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert all(d["organization_id"] == str(test_organization.id) for d in data)


def test_get_dataset(client, auth_headers, test_dataset):
    """Test getting dataset by ID"""
    response = client.get(
        f"/api/v1/datasets/{test_dataset.id}",
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(test_dataset.id)
    assert data["name"] == test_dataset.name


def test_get_dataset_unauthorized(client, test_dataset):
    """Test getting dataset without auth"""
    response = client.get(f"/api/v1/datasets/{test_dataset.id}")
    assert response.status_code == 403
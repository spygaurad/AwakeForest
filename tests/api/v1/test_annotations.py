import pytest
from app.models.dataset import Dataset, DatasetStatus
from app.models.dataset_item import DatasetItem
from app.models.project import Project


@pytest.fixture
def test_project(db, test_user, test_organization):
    project = Project(
        name="Test Project",
        organization_id=test_organization.id,
        created_by=test_user.id
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@pytest.fixture
def test_dataset(db, test_user, test_organization):
    dataset = Dataset(
        name="Test Dataset",
        storage_path="test/",
        status=DatasetStatus.READY,
        organization_id=test_organization.id,
        uploaded_by=test_user.id
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return dataset


@pytest.fixture
def test_dataset_item(db, test_dataset):
    item = DatasetItem(
        dataset_id=test_dataset.id,
        key="test/item.tif",
        uri="s3://bucket/test/item.tif",
        mime_type="image/tiff"
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def test_create_annotation(client, auth_headers, test_dataset, test_dataset_item, test_project):
    """Test creating an annotation"""
    response = client.post(
        "/api/v1/annotations",
        headers=auth_headers,
        json={
            "geometry": {
                "type": "Point",
                "coordinates": [-122.4194, 37.7749]
            },
            "annotation_type": "point",
            "class_label": "tree",
            "source": "human",
            "dataset_id": str(test_dataset.id),
            "dataset_item_id": str(test_dataset_item.id),
            "project_id": str(test_project.id),
            "properties": {"confidence": 0.95}
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["class_label"] == "tree"
    assert data["annotation_type"] == "point"


def test_create_annotation_invalid_geometry(client, auth_headers, test_dataset, test_dataset_item, test_project):
    """Test creating annotation with invalid geometry"""
    response = client.post(
        "/api/v1/annotations",
        headers=auth_headers,
        json={
            "geometry": {"invalid": "geometry"},
            "annotation_type": "point",
            "class_label": "tree",
            "source": "human",
            "dataset_id": str(test_dataset.id),
            "dataset_item_id": str(test_dataset_item.id),
            "project_id": str(test_project.id)
        }
    )
    assert response.status_code == 400


def test_list_annotations(client, auth_headers):
    """Test listing annotations"""
    response = client.get("/api/v1/annotations", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


def test_list_annotations_filtered(client, auth_headers, test_project):
    """Test listing annotations with filters"""
    response = client.get(
        f"/api/v1/annotations?project_id={test_project.id}&class_label=tree",
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
import pytest
from app.models.ml_model import MLModel, ModelType


@pytest.fixture
def test_ml_model(db):
    """Create a test ML model"""
    model = MLModel(
        name="test-yolo",
        display_name="Test YOLO",
        version="1.0.0",
        model_type=ModelType.DETECTION,
        endpoint_url="http://localhost:8010/predict",
        supported_classes=["tree", "building", "road"],
        is_active=True
    )
    db.add(model)
    db.commit()
    db.refresh(model)
    return model


def test_create_ml_model(client, auth_headers):
    """Test creating an ML model"""
    response = client.post(
        "/api/v1/ml-models",
        headers=auth_headers,
        json={
            "name": "yolo-v8",
            "display_name": "YOLO v8",
            "version": "8.0.0",
            "model_type": "detection",
            "endpoint_url": "http://localhost:8010/yolo",
            "supported_classes": ["car", "person", "bike"]
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "yolo-v8"
    assert data["is_active"] is True


def test_create_duplicate_ml_model(client, auth_headers, test_ml_model):
    """Test creating model with duplicate name"""
    response = client.post(
        "/api/v1/ml-models",
        headers=auth_headers,
        json={
            "name": test_ml_model.name,
            "display_name": "Duplicate",
            "version": "1.0.0",
            "model_type": "detection",
            "endpoint_url": "http://localhost:8010/test"
        }
    )
    assert response.status_code == 400


def test_list_ml_models(client, auth_headers, test_ml_model):
    """Test listing ML models"""
    response = client.get("/api/v1/ml-models", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert any(m["name"] == test_ml_model.name for m in data)


def test_list_public_models(client, test_ml_model):
    """Test public model listing (no auth)"""
    response = client.get("/api/v1/public/ml-models")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1


def test_get_ml_model(client, auth_headers, test_ml_model):
    """Test getting ML model by ID"""
    response = client.get(
        f"/api/v1/ml-models/{test_ml_model.id}",
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(test_ml_model.id)
    assert data["name"] == test_ml_model.name


def test_update_model_status(client, auth_headers, test_ml_model):
    """Test activating/deactivating model"""
    response = client.patch(
        f"/api/v1/ml-models/{test_ml_model.id}/status?is_active=false",
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert data["is_active"] is False


def test_delete_ml_model(client, auth_headers, test_ml_model):
    """Test deleting ML model"""
    response = client.delete(
        f"/api/v1/ml-models/{test_ml_model.id}",
        headers=auth_headers
    )
    assert response.status_code == 200
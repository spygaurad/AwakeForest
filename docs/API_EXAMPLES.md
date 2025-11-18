# API Usage Examples

This file contains example requests for all API endpoints using curl.

## Setup

First, set your base URL:
```bash
export API_URL="http://localhost:8000/api/v1"
```

---

## Authentication

### Register a New User
```bash
curl -X POST "$API_URL/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "securepassword123",
    "full_name": "John Doe"
  }'
```

### Login
```bash
# Store token in variable
TOKEN=$(curl -X POST "$API_URL/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "securepassword123"
  }' | jq -r '.access_token')

echo "Token: $TOKEN"
```

### Get Current User Info
```bash
curl -X GET "$API_URL/auth/me" \
  -H "Authorization: Bearer $TOKEN"
```

---

## Projects

### Create a Project
```bash
curl -X POST "$API_URL/projects" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Urban Planning Project",
    "description": "Annotating urban infrastructure"
  }'
```

### List Projects
```bash
curl -X GET "$API_URL/projects" \
  -H "Authorization: Bearer $TOKEN"
```

### Get Project by ID
```bash
PROJECT_ID=1
curl -X GET "$API_URL/projects/$PROJECT_ID" \
  -H "Authorization: Bearer $TOKEN"
```

### Update Project
```bash
curl -X PUT "$API_URL/projects/$PROJECT_ID" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Updated Project Name",
    "description": "Updated description"
  }'
```

### Delete Project
```bash
curl -X DELETE "$API_URL/projects/$PROJECT_ID" \
  -H "Authorization: Bearer $TOKEN"
```

---

## Images

### Upload an Image
```bash
curl -X POST "$API_URL/images?project_id=1" \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/image.tif"
```

### List Images
```bash
# All images
curl -X GET "$API_URL/images" \
  -H "Authorization: Bearer $TOKEN"

# Images for specific project
curl -X GET "$API_URL/images?project_id=1" \
  -H "Authorization: Bearer $TOKEN"
```

### Get Image with Presigned URL
```bash
IMAGE_ID=1
curl -X GET "$API_URL/images/$IMAGE_ID?include_url=true" \
  -H "Authorization: Bearer $TOKEN"
```

### Delete Image
```bash
curl -X DELETE "$API_URL/images/$IMAGE_ID" \
  -H "Authorization: Bearer $TOKEN"
```

---

## Annotations

### Create Single Annotation
```bash
curl -X POST "$API_URL/annotations" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "image_id": 1,
    "geometry": {
      "type": "Polygon",
      "coordinates": [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]]
    },
    "geometry_type": "Polygon",
    "class_label": "building",
    "class_id": 1,
    "properties": {
      "height": 50,
      "floors": 10
    },
    "notes": "High-rise building"
  }'
```

### Create Multiple Annotations (Bulk)
```bash
curl -X POST "$API_URL/annotations/bulk" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "image_id": 1,
    "annotations": [
      {
        "geometry": {"type": "Point", "coordinates": [100, 200]},
        "geometry_type": "Point",
        "class_label": "tree",
        "class_id": 2
      },
      {
        "geometry": {"type": "LineString", "coordinates": [[0, 0], [100, 100]]},
        "geometry_type": "LineString",
        "class_label": "road",
        "class_id": 3
      }
    ]
  }'
```

### List Annotations
```bash
# All annotations
curl -X GET "$API_URL/annotations" \
  -H "Authorization: Bearer $TOKEN"

# Annotations for specific image
curl -X GET "$API_URL/annotations?image_id=1" \
  -H "Authorization: Bearer $TOKEN"

# Filter by class label
curl -X GET "$API_URL/annotations?class_label=building" \
  -H "Authorization: Bearer $TOKEN"
```

### Get Annotation by ID
```bash
ANNOTATION_ID=1
curl -X GET "$API_URL/annotations/$ANNOTATION_ID" \
  -H "Authorization: Bearer $TOKEN"
```

### Update Annotation
```bash
curl -X PUT "$API_URL/annotations/$ANNOTATION_ID" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "class_label": "updated_label",
    "notes": "Updated notes",
    "status": "approved"
  }'
```

### Delete Annotation
```bash
curl -X DELETE "$API_URL/annotations/$ANNOTATION_ID" \
  -H "Authorization: Bearer $TOKEN"
```

---

## ML Models

### Register a Model
```bash
curl -X POST "$API_URL/models" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "SegFormer",
    "version": "1.0",
    "description": "Semantic segmentation model",
    "s3_model_path": "models/segformer_v1.pth",
    "model_type": "segmentation",
    "framework": "pytorch",
    "config": {
      "input_size": [512, 512],
      "num_classes": 10
    },
    "class_labels": ["background", "building", "road", "tree", "water"]
  }'
```

### List Models
```bash
# All models
curl -X GET "$API_URL/models" \
  -H "Authorization: Bearer $TOKEN"

# Active models only
curl -X GET "$API_URL/models?is_active=true" \
  -H "Authorization: Bearer $TOKEN"

# Filter by type
curl -X GET "$API_URL/models?model_type=segmentation" \
  -H "Authorization: Bearer $TOKEN"
```

### Get Model by ID
```bash
MODEL_ID=1
curl -X GET "$API_URL/models/$MODEL_ID" \
  -H "Authorization: Bearer $TOKEN"
```

### Update Model
```bash
curl -X PUT "$API_URL/models/$MODEL_ID" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "description": "Updated description",
    "is_active": true
  }'
```

### Deactivate Model
```bash
curl -X DELETE "$API_URL/models/$MODEL_ID" \
  -H "Authorization: Bearer $TOKEN"
```

---

## Predictions

### Run Prediction on Image
```bash
curl -X POST "$API_URL/predictions" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "image_id": 1,
    "model_id": 1,
    "confidence_threshold": 0.7
  }'
```

### List Predictions
```bash
# All predictions
curl -X GET "$API_URL/predictions" \
  -H "Authorization: Bearer $TOKEN"

# Predictions for specific image
curl -X GET "$API_URL/predictions?image_id=1" \
  -H "Authorization: Bearer $TOKEN"

# Predictions by model
curl -X GET "$API_URL/predictions?model_id=1" \
  -H "Authorization: Bearer $TOKEN"

# Filter by confidence
curl -X GET "$API_URL/predictions?min_confidence=0.8" \
  -H "Authorization: Bearer $TOKEN"

# Combine filters
curl -X GET "$API_URL/predictions?image_id=1&model_id=1&class_label=building&min_confidence=0.75" \
  -H "Authorization: Bearer $TOKEN"
```

### Get Prediction by ID
```bash
PREDICTION_ID=1
curl -X GET "$API_URL/predictions/$PREDICTION_ID" \
  -H "Authorization: Bearer $TOKEN"
```

### Verify/Approve Prediction
```bash
curl -X POST "$API_URL/predictions/$PREDICTION_ID/verify" \
  -H "Authorization: Bearer $TOKEN"
```

### Delete Prediction
```bash
curl -X DELETE "$API_URL/predictions/$PREDICTION_ID" \
  -H "Authorization: Bearer $TOKEN"
```

---

## Complete Workflow Example

Here's a complete workflow from registration to prediction:

```bash
# 1. Register and login
TOKEN=$(curl -s -X POST "$API_URL/auth/register" \
  -H "Content-Type: application/json" \
  -d '{"email":"workflow@example.com","password":"password123","full_name":"Workflow User"}' \
  && curl -s -X POST "$API_URL/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"workflow@example.com","password":"password123"}' \
  | jq -r '.access_token')

# 2. Create a project
PROJECT=$(curl -s -X POST "$API_URL/projects" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Demo Project","description":"Demo workflow"}')
PROJECT_ID=$(echo $PROJECT | jq -r '.id')

# 3. Upload an image
IMAGE=$(curl -s -X POST "$API_URL/images?project_id=$PROJECT_ID" \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@satellite_image.tif")
IMAGE_ID=$(echo $IMAGE | jq -r '.id')

# 4. Register a model
MODEL=$(curl -s -X POST "$API_URL/models" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name":"DemoModel","version":"1.0",
    "s3_model_path":"models/demo.pth",
    "model_type":"segmentation","framework":"pytorch",
    "class_labels":["building","road"]
  }')
MODEL_ID=$(echo $MODEL | jq -r '.id')

# 5. Run prediction
curl -X POST "$API_URL/predictions" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"image_id\":$IMAGE_ID,\"model_id\":$MODEL_ID,\"confidence_threshold\":0.7}"

# 6. Create manual annotation
curl -X POST "$API_URL/annotations" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{
    \"image_id\":$IMAGE_ID,
    \"geometry\":{\"type\":\"Polygon\",\"coordinates\":[[[0,0],[100,0],[100,100],[0,100],[0,0]]]},
    \"geometry_type\":\"Polygon\",
    \"class_label\":\"building\"
  }"

echo "✅ Workflow completed!"
echo "Project ID: $PROJECT_ID"
echo "Image ID: $IMAGE_ID"
echo "Model ID: $MODEL_ID"
```

---

## Python Usage Example

```python
import requests

BASE_URL = "http://localhost:8000/api/v1"

# Login
response = requests.post(f"{BASE_URL}/auth/login", json={
    "email": "user@example.com",
    "password": "password123"
})
token = response.json()["access_token"]

headers = {"Authorization": f"Bearer {token}"}

# Create project
project = requests.post(
    f"{BASE_URL}/projects",
    headers=headers,
    json={"name": "My Project", "description": "Test"}
).json()

# Upload image
with open("image.tif", "rb") as f:
    image = requests.post(
        f"{BASE_URL}/images?project_id={project['id']}",
        headers=headers,
        files={"file": f}
    ).json()

# Create annotation
annotation = requests.post(
    f"{BASE_URL}/annotations",
    headers=headers,
    json={
        "image_id": image["id"],
        "geometry": {"type": "Polygon", "coordinates": [[[0,0],[1,0],[1,1],[0,1],[0,0]]]},
        "geometry_type": "Polygon",
        "class_label": "building"
    }
).json()

print(f"Created annotation: {annotation['id']}")
```

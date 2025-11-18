# Database Schema

## Tables Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                          Database Schema                            │
└─────────────────────────────────────────────────────────────────────┘

users
├── id (PK)
├── email (UNIQUE)
├── hashed_password
├── full_name
├── is_active
├── is_superuser
├── created_at
└── updated_at

projects
├── id (PK)
├── name
├── description
├── owner_id (FK → users.id)
├── created_at
└── updated_at

images
├── id (PK)
├── project_id (FK → projects.id)
├── uploaded_by (FK → users.id)
├── filename
├── s3_key (UNIQUE)
├── file_size
├── width
├── height
├── bounds (JSON)
├── crs
├── metadata (JSON)
├── created_at
└── updated_at

annotations
├── id (PK)
├── image_id (FK → images.id)
├── user_id (FK → users.id)
├── geometry (JSON)
├── geometry_type
├── class_label
├── class_id
├── properties (JSON)
├── notes
├── status
├── reviewed_by (FK → users.id)
├── created_at
└── updated_at

ml_models
├── id (PK)
├── name
├── version
├── description
├── s3_model_path
├── model_type
├── framework
├── config (JSON)
├── class_labels (JSON)
├── is_active
├── created_at
└── updated_at

predictions
├── id (PK)
├── image_id (FK → images.id)
├── model_id (FK → ml_models.id)
├── geometry (JSON)
├── geometry_type
├── class_label
├── class_id
├── confidence
├── properties (JSON)
├── is_verified
├── verified_by (FK → users.id)
└── created_at
```

## Relationships

```
users (1) ─────< (N) projects
  │
  ├─────< (N) images (uploaded_by)
  │
  ├─────< (N) annotations
  │
  └─────< (N) annotations (reviewed_by)

projects (1) ─────< (N) images

images (1) ─────< (N) annotations
  │
  └─────< (N) predictions

ml_models (1) ─────< (N) predictions
```

## Field Descriptions

### users
- **id**: Primary key
- **email**: User's email address (unique, used for login)
- **hashed_password**: Bcrypt hashed password
- **full_name**: Optional user's full name
- **is_active**: Whether user account is active
- **is_superuser**: Admin privileges flag
- **created_at**: Account creation timestamp
- **updated_at**: Last modification timestamp

### projects
- **id**: Primary key
- **name**: Project name
- **description**: Project description (optional)
- **owner_id**: Foreign key to user who owns the project
- **created_at**: Project creation timestamp
- **updated_at**: Last modification timestamp

### images
- **id**: Primary key
- **project_id**: Foreign key to parent project
- **uploaded_by**: Foreign key to user who uploaded the image
- **filename**: Original filename
- **s3_key**: Unique path in S3 bucket
- **file_size**: File size in bytes
- **width**: Image width in pixels
- **height**: Image height in pixels
- **bounds**: Geospatial bounds as JSON `{minx, miny, maxx, maxy}`
- **crs**: Coordinate Reference System (e.g., "EPSG:4326")
- **metadata**: Additional image metadata as JSON
- **created_at**: Upload timestamp
- **updated_at**: Last modification timestamp

### annotations
- **id**: Primary key
- **image_id**: Foreign key to annotated image
- **user_id**: Foreign key to user who created annotation
- **geometry**: GeoJSON geometry object
- **geometry_type**: Type of geometry (Point, LineString, Polygon, etc.)
- **class_label**: Classification label (e.g., "building", "road")
- **class_id**: Optional numeric class identifier
- **properties**: Additional properties as JSON
- **notes**: Text notes about the annotation
- **status**: Review status ("pending", "approved", "rejected")
- **reviewed_by**: Foreign key to reviewing user (optional)
- **created_at**: Creation timestamp
- **updated_at**: Last modification timestamp

### ml_models
- **id**: Primary key
- **name**: Model name
- **version**: Model version (e.g., "1.0", "2.1")
- **description**: Model description
- **s3_model_path**: Path to model weights in S3
- **model_type**: Type of model (segmentation, classification, detection)
- **framework**: ML framework (pytorch, tensorflow, onnx)
- **config**: Model configuration as JSON (input size, hyperparameters, etc.)
- **class_labels**: List of class names the model can predict
- **is_active**: Whether model is active/available for use
- **created_at**: Registration timestamp
- **updated_at**: Last modification timestamp

### predictions
- **id**: Primary key
- **image_id**: Foreign key to predicted image
- **model_id**: Foreign key to model that generated prediction
- **geometry**: GeoJSON geometry object
- **geometry_type**: Type of geometry
- **class_label**: Predicted class label
- **class_id**: Numeric class identifier
- **confidence**: Confidence score (0.0 to 1.0)
- **properties**: Additional prediction properties as JSON
- **is_verified**: Whether prediction has been verified by user
- **verified_by**: Foreign key to verifying user (optional)
- **created_at**: Prediction timestamp

## Indexes

For optimal query performance, the following indexes are recommended:

- **users**: email (unique)
- **projects**: owner_id
- **images**: project_id, uploaded_by, s3_key (unique)
- **annotations**: image_id, user_id, class_label
- **ml_models**: name + version (composite unique), model_type, is_active
- **predictions**: image_id, model_id, class_label, confidence

## Data Types

### JSON Fields

**bounds** (in images):
```json
{
  "minx": -180.0,
  "miny": -90.0,
  "maxx": 180.0,
  "maxy": 90.0
}
```

**geometry** (in annotations/predictions) - GeoJSON format:
```json
{
  "type": "Polygon",
  "coordinates": [
    [[100.0, 0.0], [101.0, 0.0], [101.0, 1.0], [100.0, 1.0], [100.0, 0.0]]
  ]
}
```

**properties** (in annotations/predictions):
```json
{
  "area": 1250.5,
  "perimeter": 150.2,
  "custom_field": "value"
}
```

**config** (in ml_models):
```json
{
  "input_size": [512, 512],
  "num_classes": 10,
  "batch_size": 16,
  "learning_rate": 0.001
}
```

**class_labels** (in ml_models):
```json
["background", "building", "road", "tree", "water", "vehicle"]
```

## Query Examples

### Get all images in a project with their annotation counts
```sql
SELECT i.*, COUNT(a.id) as annotation_count
FROM images i
LEFT JOIN annotations a ON i.id = a.image_id
WHERE i.project_id = 1
GROUP BY i.id;
```

### Get predictions above confidence threshold
```sql
SELECT p.*, m.name as model_name
FROM predictions p
JOIN ml_models m ON p.model_id = m.id
WHERE p.confidence >= 0.8
  AND p.image_id = 1
ORDER BY p.confidence DESC;
```

### Get user's projects with statistics
```sql
SELECT 
  p.*,
  COUNT(DISTINCT i.id) as image_count,
  COUNT(DISTINCT a.id) as annotation_count
FROM projects p
LEFT JOIN images i ON p.id = i.project_id
LEFT JOIN annotations a ON i.id = a.image_id
WHERE p.owner_id = 1
GROUP BY p.id;
```

### Find images without annotations
```sql
SELECT i.*
FROM images i
LEFT JOIN annotations a ON i.id = a.image_id
WHERE a.id IS NULL;
```

## Cascade Behaviors

- Deleting a **user** does NOT cascade (would need manual handling)
- Deleting a **project** cascades to delete all its **images**
- Deleting an **image** cascades to delete all its **annotations** and **predictions**
- Deleting an **ml_model** does NOT cascade (predictions remain for historical tracking)

## Constraints

1. **Email uniqueness**: Each user must have a unique email
2. **S3 key uniqueness**: Each image must have a unique S3 key
3. **Model version**: Combination of (name, version) must be unique for ml_models
4. **Confidence range**: Predictions.confidence must be between 0.0 and 1.0
5. **Foreign keys**: All foreign key relationships must reference existing records

## Performance Considerations

1. **Indexes**: Key foreign keys and frequently queried fields are indexed
2. **JSON fields**: PostgreSQL JSONB type allows efficient querying and indexing
3. **Connection pooling**: Configured in SQLAlchemy for optimal performance
4. **Cascade deletes**: Defined at database level for data integrity

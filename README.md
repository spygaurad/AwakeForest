# AwakeForest

**AwakeForest** is a modular, cloud-native platform designed for the high-precision analysis and annotation of large-scale forest imagery. By integrating advanced machine learning with professional geospatial tools, the platform enables researchers to transform massive orthomosaics into actionable environmental data.

## Core Objectives

### Scalable Forest Monitoring
Facilitate the exploration of high-resolution forest datasets (COGs) without the need for time-consuming data preprocessing or local storage.

### AI-Assisted Annotation
Accelerate the labeling of complex biological features (such as individual tree crowns) using state-of-the-art models like **YOLO** and **Segment Anything (SAM/SAM2)**.

### Unified Spatial Intelligence
Maintain a consistent **“Source of Truth”** by storing annotations as absolute geographic coordinates, allowing data to be shared and compared across different sensors and timeframes.

## Features

- ✅ JWT Authentication
- ✅ User Management
- ✅ Project Management
- ✅ Image Upload to S3
- ✅ Annotation CRUD Operations
- ✅ ML Model Registry
- ✅ Prediction Generation
- ✅ PostgreSQL Database with SQLAlchemy
- ✅ Database Migrations with Alembic
- ✅ RESTful API Design

## Tech Stack

- **Framework**: FastAPI 0.109+
- **Database**: PostgreSQL with SQLAlchemy ORM
- **Storage**: AWS S3 for images
- **Authentication**: JWT with bcrypt password hashing
- **Migrations**: Alembic
- **Python**: 3.10+

## Project Structure

```
annotation-backend/
├── alembic/                    # Database migrations
│   ├── env.py
│   └── script.py.mako
├── app/
│   ├── api/
│   │   └── v1/
│   │       ├── endpoints/      # API endpoints
│   │       │   ├── auth.py
│   │       │   ├── projects.py
│   │       │   ├── images.py
│   │       │   ├── annotations.py
│   │       │   ├── models.py
│   │       │   └── predictions.py
│   │       └── router.py
│   ├── core/                   # Core functionality
│   │   ├── database.py
│   │   ├── security.py
│   │   └── storage.py
│   ├── models/                 # SQLAlchemy models
│   │   ├── user.py
│   │   ├── project.py
│   │   ├── image.py
│   │   ├── annotation.py
│   │   ├── ml_model.py
│   │   └── prediction.py
│   ├── schemas/                # Pydantic schemas
│   │   ├── user.py
│   │   ├── project.py
│   │   ├── image.py
│   │   ├── annotation.py
│   │   ├── ml_model.py
│   │   └── prediction.py
│   ├── config.py               # Configuration
│   └── main.py                 # FastAPI app
├── .env.example                # Environment variables template
├── requirements.txt            # Python dependencies
├── alembic.ini                 # Alembic configuration
└── README.md
```

## Setup Instructions

### 1. Prerequisites

- Python 3.10+
- PostgreSQL 14+
- AWS S3 account (or compatible object storage)

### 2. Clone and Install

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Configuration

```bash
# Copy example environment file
cp .env.example .env

# Edit .env with your configuration
# Update the following:
# - DATABASE_URL
# - SECRET_KEY (generate with: openssl rand -hex 32)
# - AWS credentials
# - S3 bucket name
```

### 4. Database Setup

#### Create a DB in Supabase
```bash
# Initiate tables
alembic revision --autogenerate -m "initial tables"

# Run migrations
alembic upgrade head
```

### 5. Run the Application

```bash
# Development mode
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Production mode
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

The API will be available at:
- API: http://localhost:8000
- Interactive Docs: http://localhost:8000/docs
<!-- - ReDoc: http://localhost:8000/redoc -->

## API Endpoints

### Authentication
- `POST /api/v1/auth/register` - Register new user
- `POST /api/v1/auth/login` - Login and get JWT token
- `GET /api/v1/auth/me` - Get current user info

### Projects
- `POST /api/v1/projects` - Create project
- `GET /api/v1/projects` - List projects
- `GET /api/v1/projects/{id}` - Get project
- `PUT /api/v1/projects/{id}` - Update project
- `DELETE /api/v1/projects/{id}` - Delete project

### Images
- `POST /api/v1/images` - Upload image
- `GET /api/v1/images` - List images
- `GET /api/v1/images/{id}` - Get image with presigned URL
- `DELETE /api/v1/images/{id}` - Delete image

### Annotations
- `POST /api/v1/annotations` - Create annotation
- `POST /api/v1/annotations/bulk` - Create multiple annotations
- `GET /api/v1/annotations` - List annotations
- `GET /api/v1/annotations/{id}` - Get annotation
- `PUT /api/v1/annotations/{id}` - Update annotation
- `DELETE /api/v1/annotations/{id}` - Delete annotation

### ML Models
- `POST /api/v1/models` - Register model
- `GET /api/v1/models` - List models
- `GET /api/v1/models/{id}` - Get model
- `PUT /api/v1/models/{id}` - Update model
- `DELETE /api/v1/models/{id}` - Deactivate model

### Predictions
- `POST /api/v1/predictions` - Run prediction
- `GET /api/v1/predictions` - List predictions
- `GET /api/v1/predictions/{id}` - Get prediction
- `POST /api/v1/predictions/{id}/verify` - Verify prediction
- `DELETE /api/v1/predictions/{id}` - Delete prediction

## Authentication

All endpoints (except `/auth/register` and `/auth/login`) require authentication.

Include the JWT token in the Authorization header:
```
Authorization: Bearer <your-token>
```

Example using curl:
```bash
# Login
TOKEN=$(curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"password"}' \
  | jq -r '.access_token')

# Use token
curl http://localhost:8000/api/v1/projects \
  -H "Authorization: Bearer $TOKEN"
```

## Database Migrations

```bash
# Create a new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback one migration
alembic downgrade -1

# Show current revision
alembic current

# Show migration history
alembic history
```

## Data Models

### User
- Email-based authentication
- Password hashing with bcrypt
- Active/inactive status
- Superuser flag

### Project
- User-owned projects
- Contains multiple images
- Tracks creation/update timestamps

### Image
- Stored in S3
- Linked to project
- Geospatial metadata (bounds, CRS)
- Support for GeoTIFF files

### Annotation
- Manual user annotations
- GeoJSON geometry format
- Class labels and properties
- Review status tracking

### ML Model
- Model registry with versioning
- Stored in S3
- Configuration and class labels
- Active/inactive status

### Prediction
- Auto-generated by ML models
- Confidence scores
- Can be verified and converted to annotations
- Links to both image and model

## ML Model Integration

The prediction endpoint includes a placeholder for model inference. To integrate your models:

1. **Load Model**: Download from S3 and load into memory
2. **Preprocess**: Load and preprocess the GeoTIFF image
3. **Inference**: Run model prediction
4. **Post-process**: Convert output to GeoJSON format
5. **Save**: Store predictions in database

Example structure in `app/services/ml_inference.py`:

```python
class ModelInference:
    def __init__(self, model_id: int):
        # Load model from S3
        pass
    
    def predict(self, image_path: str) -> List[dict]:
        # Run inference
        pass
```

## Development

### Code Style
- Follow PEP 8
- Use type hints
- Document functions with docstrings

### Testing
```bash
# Install dev dependencies
pip install pytest pytest-asyncio httpx

# Run tests
pytest
```

## Deployment

### Docker

```dockerfile
FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Environment Variables for Production

- Set `ENVIRONMENT=production`
- Set `DEBUG=False`
- Use strong `SECRET_KEY`
- Configure proper CORS origins
- Use connection pooling for database
- Enable SSL/HTTPS

## Security Considerations

- ✅ Passwords are hashed with bcrypt
- ✅ JWT tokens for authentication
- ✅ CORS configured
- ✅ SQL injection prevention (SQLAlchemy)
- ⚠️ Add rate limiting in production
- ⚠️ Add request size limits
- ⚠️ Implement API key rotation
- ⚠️ Add logging and monitoring

## Next Steps

1. **Implement actual ML inference** in `predictions.py`
2. **Add WebSocket support** for real-time updates
3. **Implement background tasks** with Celery/Redis
4. **Add comprehensive tests**
5. **Set up CI/CD pipeline**
6. **Add monitoring and logging** (Prometheus, Grafana)
7. **Implement chatbot endpoints** for future integration
8. **Add data export functionality** (GeoJSON, COCO format)

## License

MIT License

## Support

For issues and questions, please open an issue on the repository.

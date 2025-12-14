# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

GeoMind Backend is a FastAPI-based geospatial image annotation tool with ML model integration. It supports:
- Multi-user authentication with JWT
- Organization and project management
- Dataset management with geospatial image uploads (GeoTIFF/COG)
- Manual annotation with GeoJSON geometries
- ML model registry and prediction generation
- S3/MinIO storage integration
- TiTiler for Cloud Optimized GeoTIFF (COG) streaming

## Development Commands

### Environment Setup
```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your configuration (DATABASE_URL, SECRET_KEY, AWS credentials)
```

### Database Operations
```bash
# Create a new migration after model changes
alembic revision --autogenerate -m "description of changes"

# Apply all pending migrations
alembic upgrade head

# Rollback one migration
alembic downgrade -1

# View current migration version
alembic current

# View migration history
alembic history
```

Note: Database URL is configured via DATABASE_URL in .env. The app initializes PostGIS extension automatically on startup.

### Running the Application
```bash
# Development mode (with auto-reload)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8011

# Alternative using main.py directly
python app/main.py

# Production mode (4 workers)
uvicorn app.main:app --host 0.0.0.0 --port 8011 --workers 4
```

API Documentation available at:
- Swagger UI: http://localhost:8011/docs
- ReDoc: http://localhost:8011/redoc

### Testing
```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run specific test file
pytest tests/api/test_auth.py

# Run tests with coverage
pytest --cov=app
```

## Architecture

### Application Structure

```
app/
├── main.py              # FastAPI app initialization, CORS, TiTiler setup
├── config.py            # Environment-based settings (Pydantic BaseSettings)
├── api/v1/
│   ├── router.py        # Main API router aggregating all endpoints
│   └── endpoints/       # Individual endpoint modules
│       ├── auth.py      # User registration, login, JWT
│       ├── users.py     # User management
│       ├── organizations.py  # Multi-tenant organization support
│       ├── projects.py  # Project CRUD
│       ├── datasets.py  # Dataset management
│       ├── annotations.py  # Annotation CRUD
│       ├── ml_models.py # Model registry
│       ├── predictions.py  # Prediction generation & verification
│       ├── storage.py   # Direct S3/MinIO operations
│       └── inference.py # ML inference endpoints
├── core/
│   ├── database.py      # SQLAlchemy engine, session, PostGIS init
│   ├── security.py      # JWT creation/validation, password hashing
│   ├── storage.py       # S3/MinIO operations (upload, download, presigned URLs)
│   └── geospatial.py    # CRS transformation, geometry validation/manipulation
├── models/              # SQLAlchemy ORM models
│   ├── user.py
│   ├── organization.py
│   ├── project.py
│   ├── dataset.py
│   ├── dataset_item.py
│   ├── annotation.py
│   ├── ml_model.py
│   ├── prediction.py
│   └── job.py          # Async job tracking
├── schemas/             # Pydantic request/response schemas
└── services/            # Business logic layer
    ├── annotation_service.py
    ├── ml_model_service.py
    ├── storage_service.py
    └── prediction.py
```

### Key Architectural Patterns

**Multi-Tenancy**: Organizations → Projects → Datasets → DatasetItems. Users belong to organizations with role-based access.

**Authentication Flow**:
1. User registers/logs in via `/api/v1/auth/*` endpoints
2. JWT token returned and stored in HTTP-only cookie (configurable)
3. Token required in Authorization header: `Bearer <token>`
4. Current user extracted via `get_current_user()` dependency

**Storage Strategy**:
- Development: MinIO (local S3-compatible storage)
- Production: AWS S3
- Environment detection in `app.config.settings.ENVIRONMENT`
- TiTiler configured to read from storage via environment variables in `main.py:lifespan()`

**Geospatial Handling**:
- Images stored as GeoTIFF/COG format in S3/MinIO
- TiTiler provides `/cog/*` endpoints for tile serving
- Annotations stored as GeoJSON in PostgreSQL/PostGIS
- CRS transformations handled in `core/geospatial.py`

**Database Models Relationships**:
- User → Organizations (many-to-many via OrganizationMember)
- Organization → Projects → Datasets → DatasetItems
- DatasetItem → Annotations (one-to-many)
- DatasetItem + MLModel → Predictions (many-to-many)
- Job system for tracking async operations (inference, batch processing)

### Storage Configuration

The app supports both MinIO (development) and AWS S3 (production):

**Development (MinIO)**:
- Set `ENVIRONMENT=development` in .env
- Set `AWS_ENDPOINT_URL=http://127.0.0.1:9100` (or your MinIO URL)
- Credentials in `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`
- TiTiler automatically configured for MinIO in `main.py:lifespan()`

**Production (AWS S3)**:
- Set `ENVIRONMENT=production` in .env
- Set AWS credentials and region
- No endpoint URL needed

### Database Schema Notes

**PostGIS Extension**: Automatically enabled on startup via `init_postgis()` in `core/database.py`

**Key Enums**:
- `AnnotationType`: POINT, LINESTRING, POLYGON, MULTIPOINT, MULTILINESTRING, MULTIPOLYGON
- `ModelType`: CLASSIFICATION, DETECTION, SEGMENTATION, CUSTOM
- `PredictionStatus`: PENDING, PROCESSING, COMPLETED, FAILED, VERIFIED
- `JobType`: INFERENCE, TRAINING, EXPORT, IMPORT
- `JobStatus`: PENDING, RUNNING, COMPLETED, FAILED, CANCELLED

**Important Columns**:
- Most models have `created_at`, `updated_at` timestamps
- Foreign keys use cascading deletes where appropriate
- GeoJSON geometries stored as JSON type
- Confidence scores for predictions are float (0.0-1.0)

## Code Style & Patterns

**Dependencies**: Use FastAPI dependency injection for:
- Database sessions: `db: Session = Depends(get_db)`
- Current user: `current_user: User = Depends(get_current_user)`
- Authorization checks: Create custom dependencies like `get_current_active_user`

**Error Handling**: Raise `HTTPException` with appropriate status codes:
- 401: Unauthorized
- 403: Forbidden
- 404: Not Found
- 422: Validation Error

**Type Hints**: All functions use type hints. Follow existing patterns.

**Pydantic Models**: Use separate schemas for Create, Update, and Response operations.

## Common Development Patterns

### Adding a New Endpoint
1. Create Pydantic schemas in `app/schemas/`
2. Create SQLAlchemy model in `app/models/` (if new entity)
3. Create migration: `alembic revision --autogenerate -m "description"`
4. Apply migration: `alembic upgrade head`
5. Create endpoint in `app/api/v1/endpoints/`
6. Register router in `app/api/v1/router.py`
7. Add tests in `tests/api/`

### Working with Geometry
- Use `shapely` for geometry operations
- Transform CRS using functions in `core/geospatial.py`
- Validate geometry with `validate_geometry()` before saving
- Store as GeoJSON format in database

### S3/MinIO Operations
Use functions from `core/storage.py`:
- `upload_file()`: Upload to storage
- `generate_presigned_url()`: Get temporary download URL
- `delete_file()`: Remove from storage

### Authentication
Protected endpoints should use:
```python
from app.core.security import get_current_user

@router.get("/protected")
async def protected_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # current_user is authenticated
    pass
```

## Environment Variables

Required variables (see `.env.example`):
- `DATABASE_URL`: PostgreSQL connection string
- `SECRET_KEY`: JWT secret (generate with `openssl rand -hex 32`)
- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`: Storage credentials
- `ENVIRONMENT`: "development" or "production"
- `ALLOWED_ORIGINS`: CORS origins (comma-separated)

Optional:
- `AWS_ENDPOINT_URL`: MinIO endpoint for development
- `AWS_REGION`: AWS region (default: us-east-1)
- `DEBUG`: Enable debug mode
- `ACCESS_TOKEN_EXPIRE_MINUTES`: JWT expiration

## Known Limitations & TODOs

- ML inference in `predictions.py` is partially implemented - needs actual model loading/inference logic
- WebSocket support not yet implemented for real-time updates
- Background task processing could benefit from Celery/Redis integration
- Some endpoints may need additional authorization checks for multi-tenant scenarios
- Rate limiting not implemented

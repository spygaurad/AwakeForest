# Quick Reference Guide

## ⚡ 5-Minute Setup

```bash
# 1. Setup
cd annotation-backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. Configure
cp .env.example .env
# Edit .env with your settings

# 3. Database
alembic upgrade head

# 4. Run
uvicorn app.main:app --reload
```

## 🔗 Essential URLs

- API: http://localhost:8000
- Docs: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health: http://localhost:8000/health

## 🔐 Auth Flow

```bash
# Register
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"pass123"}'

# Login & Get Token
TOKEN=$(curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"pass123"}' \
  | jq -r '.access_token')

# Use Token
curl http://localhost:8000/api/v1/projects \
  -H "Authorization: Bearer $TOKEN"
```

## 📁 File Locations

```
Key Files:
├── app/main.py              → FastAPI app entry
├── app/config.py            → Settings
├── app/core/security.py     → JWT & auth
├── app/models/              → Database models
├── app/schemas/             → Request/response schemas
└── app/api/v1/endpoints/    → API routes

Config:
├── .env                     → Your settings (create from .env.example)
├── alembic.ini              → Migration config
└── requirements.txt         → Dependencies
```

## 🗄️ Database Commands

```bash
# Create migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1

# Current version
alembic current
```

## 🚀 Common Tasks

### Create a Complete Workflow
```python
import requests

BASE = "http://localhost:8000/api/v1"

# 1. Login
r = requests.post(f"{BASE}/auth/login", 
    json={"email": "user@example.com", "password": "pass"})
token = r.json()["access_token"]
headers = {"Authorization": f"Bearer {token}"}

# 2. Create project
project = requests.post(f"{BASE}/projects", 
    headers=headers, 
    json={"name": "My Project"}).json()

# 3. Upload image
with open("image.tif", "rb") as f:
    image = requests.post(
        f"{BASE}/images?project_id={project['id']}", 
        headers=headers, 
        files={"file": f}).json()

# 4. Create annotation
annotation = requests.post(f"{BASE}/annotations",
    headers=headers,
    json={
        "image_id": image["id"],
        "geometry": {"type": "Polygon", "coordinates": [...]},
        "geometry_type": "Polygon",
        "class_label": "building"
    }).json()
```

## 🔧 Environment Variables

Required in `.env`:
```bash
DATABASE_URL=postgresql://user:pass@localhost/dbname
SECRET_KEY=your-secret-key-here
AWS_ACCESS_KEY_ID=your-aws-key
AWS_SECRET_ACCESS_KEY=your-aws-secret
S3_BUCKET_NAME=your-bucket-name
```

## 🐛 Troubleshooting

### Database Connection Error
```bash
# Check PostgreSQL is running
pg_isready

# Create database if needed
createdb annotation_db
```

### Migration Error
```bash
# Reset migrations (CAUTION: deletes data)
alembic downgrade base
alembic upgrade head
```

### Import Error
```bash
# Ensure virtual environment is activated
source venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt
```

### S3 Connection Error
```bash
# Verify AWS credentials
aws s3 ls s3://your-bucket-name

# Check .env file has correct AWS keys
```

## 🧪 Testing

```bash
# Install test dependencies
pip install pytest pytest-asyncio httpx

# Run tests
pytest

# Run with coverage
pytest --cov=app tests/
```

## 📊 Model Schema Quick Reference

```python
# User
{
    "email": str,
    "password": str,
    "full_name": str (optional)
}

# Project
{
    "name": str,
    "description": str (optional)
}

# Image Upload
multipart/form-data with "file" field

# Annotation
{
    "image_id": int,
    "geometry": dict,  # GeoJSON
    "geometry_type": str,
    "class_label": str,
    "properties": dict (optional)
}

# Prediction Request
{
    "image_id": int,
    "model_id": int,
    "confidence_threshold": float (0-1)
}
```

## 🔍 Useful Database Queries

```sql
-- Find images without annotations
SELECT i.* FROM images i
LEFT JOIN annotations a ON i.id = a.image_id
WHERE a.id IS NULL;

-- Count annotations by class
SELECT class_label, COUNT(*) 
FROM annotations 
GROUP BY class_label;

-- Get high-confidence predictions
SELECT * FROM predictions 
WHERE confidence > 0.9 
ORDER BY confidence DESC;
```

## 🐳 Docker Commands

```bash
# Start services
docker-compose up -d

# View logs
docker-compose logs -f backend

# Stop services
docker-compose down

# Rebuild
docker-compose up --build
```

## 📝 Common Modifications

### Add New Endpoint
1. Create function in `app/api/v1/endpoints/`
2. Add route decorator
3. Update router in `router.py`

### Add Database Field
1. Modify model in `app/models/`
2. Update schema in `app/schemas/`
3. Generate migration: `alembic revision --autogenerate`
4. Apply: `alembic upgrade head`

### Add New Model Type
1. Register in `app/models/ml_model.py`
2. Add to class_labels
3. Implement inference logic

## 💾 Backup & Restore

```bash
# Backup database
pg_dump annotation_db > backup.sql

# Restore
psql annotation_db < backup.sql

# Backup S3
aws s3 sync s3://your-bucket ./s3-backup
```

## 🎯 Performance Tips

1. **Use indexes** on frequently queried fields
2. **Enable connection pooling** (already configured)
3. **Use pagination** for large result sets
4. **Cache S3 URLs** with presigned URLs
5. **Use background tasks** for heavy operations

## 📚 Key Documentation

- FastAPI Docs: https://fastapi.tiangolo.com
- SQLAlchemy: https://docs.sqlalchemy.org
- Alembic: https://alembic.sqlalchemy.org
- Pydantic: https://docs.pydantic.dev

## 🎨 Code Style

```python
# Good endpoint structure
@router.post("", response_model=ResponseSchema)
async def create_item(
    data: CreateSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new item."""
    # Validation
    # Business logic
    # Save to database
    return item
```

## ⚠️ Security Checklist

- [ ] SECRET_KEY is strong and secret
- [ ] DEBUG=False in production
- [ ] CORS origins are restricted
- [ ] Database uses SSL
- [ ] S3 bucket has proper permissions
- [ ] Rate limiting enabled
- [ ] HTTPS configured
- [ ] Logs don't contain secrets

## 🚀 Production Deployment

```bash
# Build Docker image
docker build -t annotation-backend .

# Run with production settings
docker run -p 8000:8000 \
  -e DATABASE_URL=$DATABASE_URL \
  -e SECRET_KEY=$SECRET_KEY \
  annotation-backend

# Or use docker-compose
docker-compose -f docker-compose.prod.yml up -d
```

## 📞 Getting Help

1. Check logs: `docker-compose logs backend`
2. Verify .env: `cat .env`
3. Test database: `psql $DATABASE_URL`
4. Check S3: `aws s3 ls s3://bucket`
5. Review API docs: http://localhost:8000/docs

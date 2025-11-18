# Updated Backend - Integration with YOLO Service

## 🎯 What's New

### New Features:
1. ✅ **Public Model Support** - Models can be public (no login) or private (login required)
2. ✅ **YOLO Service Integration** - Proxies inference requests to your YOLO service (port 8010)
3. ✅ **Optional Authentication** - Some endpoints work with or without login
4. ✅ **Supabase Support** - Ready for Supabase PostgreSQL (easy migration to RDS later)
5. ✅ **GeoTIFF Processing** - Full support for large orthomosaic files

### New Endpoints:
- `POST /api/v1/inference/upload` - Upload image for inference (public or protected)
- `POST /api/v1/inference/geotiff` - Process full GeoTIFF (protected)
- `GET /api/v1/models/public` - List public models (no auth)
- `GET /api/v1/inference/health` - Check YOLO service status

---

## 🚀 Quick Setup

### 1. Create Supabase Database (5 min)

```bash
1. Go to https://supabase.com
2. Create free account
3. New Project → "annotation-tool"
4. Choose region
5. Set database password (save it!)
6. Wait 2 minutes

7. Get connection string:
   Dashboard → Settings → Database → Connection String (URI)
   
   Example:
   postgresql://postgres:[YOUR-PASSWORD]@db.xxxxx.supabase.co:5432/postgres
```

### 2. Install Dependencies

```bash
cd annotation-backend-updated
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure Environment

```bash
cp .env.example .env
```

Edit `.env`:
```env
# Supabase PostgreSQL
DATABASE_URL=postgresql://postgres:[YOUR-PASSWORD]@db.[PROJECT-ID].supabase.co:5432/postgres

# Generate secret key
SECRET_KEY=run-this-openssl-rand-hex-32

# AWS S3 (for image storage)
AWS_ACCESS_KEY_ID=your-key
AWS_SECRET_ACCESS_KEY=your-secret
S3_BUCKET_NAME=your-bucket

# YOLO Service
YOLO_SERVICE_URL=http://localhost:8010
YOLO_SERVICE_TIMEOUT=300
```

### 4. Run Migrations

```bash
# Create new migration for model changes
alembic revision --autogenerate -m "add public flag and endpoint url to models"

# Apply migrations
alembic upgrade head
```

### 5. Seed Database with Your Model

```python
# Create a Python script: seed_model.py

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models.ml_model import MLModel
import os
from dotenv import load_dotenv

load_dotenv()

engine = create_engine(os.getenv("DATABASE_URL"))
Session = sessionmaker(bind=engine)
db = Session()

# Add YOLO11x-Ortho model
yolo_model = MLModel(
    name="YOLO11x-Ortho",
    version="1.0",
    description="High-accuracy orthomosaic object detection model",
    s3_model_path=None,  # External service, no S3 path needed
    model_type="detection",
    framework="yolo",
    config={
        "input_size": 800,
        "conf_threshold": 0.25,
        "iou_threshold": 0.7
    },
    class_labels=["tree", "building", "vehicle"],  # Your classes
    is_public=True,  # ← Anyone can use without login
    endpoint_url="http://localhost:8010",  # ← Your YOLO service
    supported_operations=["upload", "geotiff"],
    is_active=True
)

db.add(yolo_model)
db.commit()

print(f"✓ Created model: {yolo_model.name} (ID: {yolo_model.id})")
db.close()
```

Run it:
```bash
python seed_model.py
```

### 6. Start Backend

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 7. Start Your YOLO Service

In another terminal:
```bash
cd /path/to/your/yolo/service
python yolo_service.py
```

---

## 🔧 Architecture

```
┌──────────────┐     ┌──────────────────┐     ┌─────────────┐
│   Frontend   │────▶│  FastAPI Backend │────▶│  Supabase   │
│   :3000      │     │  :8000           │     │  PostgreSQL │
└──────────────┘     └──────────────────┘     └─────────────┘
                              │
                              │  Proxy inference requests
                              ▼
                     ┌──────────────────┐
                     │  YOLO Service    │
                     │  :8010           │
                     │  (Your code)     │
                     └──────────────────┘
```

---

## 📡 API Endpoints

### Public Endpoints (No Auth):

```bash
# List public models
GET /api/v1/models/public

# Run inference on uploaded image (public models only)
POST /api/v1/inference/upload
  - file: image file (800x800)
  - model_id: int (must be public model)
  - conf_threshold: float (default 0.25)
  - iou_threshold: float (default 0.7)

# Check YOLO service health
GET /api/v1/inference/health
```

### Protected Endpoints (Auth Required):

```bash
# Upload GeoTIFF
POST /api/v1/images
  - file: GeoTIFF file
  - project_id: int (optional)

# Process GeoTIFF with model
POST /api/v1/inference/geotiff
  - image_id: int
  - model_id: int
  - crop_size: int (default 800)
  - stride: int (default 400)
  - conf_threshold: float (default 0.25)
  - iou_threshold: float (default 0.7)

# All other existing endpoints (projects, annotations, etc.)
```

---

## 🧪 Testing

### Test Public Inference

```bash
curl -X POST "http://localhost:8000/api/v1/inference/upload" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@test_image.jpg" \
  -F "model_id=1" \
  -F "conf_threshold=0.25" \
  -F "iou_threshold=0.7"
```

### Test Model Listing

```bash
curl "http://localhost:8000/api/v1/models/public"
```

### Test YOLO Service Health

```bash
curl "http://localhost:8000/api/v1/inference/health"
```

---

## 🗄️ Database Schema Changes

### MLModel Table (Updated):

```sql
ml_models:
  - id (int, PK)
  - name (string)
  - version (string)
  - description (text)
  - s3_model_path (string, nullable)  ← Now optional
  - model_type (string)
  - framework (string)
  - config (json)
  - class_labels (json)
  - is_public (boolean) ← NEW: true = anyone can use
  - endpoint_url (string) ← NEW: URL of model service
  - supported_operations (json) ← NEW: ["upload", "geotiff"]
  - is_active (boolean)
  - created_at (timestamp)
  - updated_at (timestamp)
```

---

## 🔄 Migration Path

### Now (Supabase):
```
Backend → Supabase PostgreSQL
          ↓
       Easy setup, free
```

### Later (AWS RDS):
```bash
# 1. Export from Supabase
pg_dump -h db.xxx.supabase.co ... > backup.sql

# 2. Import to RDS
psql -h your-rds-endpoint ... < backup.sql

# 3. Update .env
DATABASE_URL=postgresql://...@your-rds-endpoint.../dbname

# 4. Restart backend
# Done!
```

---

## 🔐 Authentication Flow

### Public Model Usage:
```
1. User uploads image
2. Backend checks model.is_public == True
3. Forwards to YOLO service
4. Returns detections
5. (Optional) Saves to DB if user logged in
```

### Private Model Usage:
```
1. User must be logged in
2. Backend verifies JWT token
3. Checks model permission
4. Forwards to YOLO service
5. Saves to user's project
```

---

## 📝 Environment Variables

### Required:
- `DATABASE_URL` - Supabase or PostgreSQL connection string
- `SECRET_KEY` - JWT secret (generate with: `openssl rand -hex 32`)
- `AWS_ACCESS_KEY_ID` - AWS credentials
- `AWS_SECRET_ACCESS_KEY` - AWS credentials
- `S3_BUCKET_NAME` - S3 bucket for images

### Optional:
- `YOLO_SERVICE_URL` - Default: http://localhost:8010
- `YOLO_SERVICE_TIMEOUT` - Default: 300 seconds
- `ALLOWED_ORIGINS` - CORS origins

---

## 🐛 Troubleshooting

### "Cannot connect to database"
```bash
# Check Supabase connection string
psql "your-connection-string-here"

# Verify DATABASE_URL in .env
cat .env | grep DATABASE_URL
```

### "YOLO service not available"
```bash
# Check if YOLO service is running
curl http://localhost:8010/health

# Start YOLO service
python yolo_service.py
```

### "Module not found: pydantic_settings"
```bash
pip install pydantic-settings
```

### "Metadata column conflict"
```bash
# Already fixed in ml_model.py
# If you see this, run: alembic upgrade head
```

---

## 📚 Next Steps

1. ✅ Setup Supabase database
2. ✅ Install dependencies
3. ✅ Configure .env
4. ✅ Run migrations
5. ✅ Seed your YOLO model
6. ✅ Start backend
7. ✅ Start YOLO service
8. ✅ Test with curl or Postman
9. ✅ Connect frontend

---

## 🎯 Key Files Changed

- `requirements.txt` - Added httpx, aiohttp
- `.env.example` - Added YOLO service config
- `app/models/ml_model.py` - Added is_public, endpoint_url, supported_operations
- `app/core/security.py` - Added get_current_user_optional()
- `app/api/v1/endpoints/inference.py` - NEW: YOLO service proxy
- `app/api/v1/endpoints/models.py` - Added /public endpoint
- `app/api/v1/router.py` - Added inference router

---

## ✅ Ready!

Your backend now:
- ✅ Works with Supabase
- ✅ Supports public models
- ✅ Integrates with your YOLO service
- ✅ Easy to migrate to RDS later
- ✅ Ready for frontend connection

**Start backend:** `uvicorn app.main:app --reload`
**API Docs:** http://localhost:8000/docs

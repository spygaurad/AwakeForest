# Database Migration Guide

## ⚠️ Common Migration Issues & Solutions

### Issue 1: ValidationError for YOLO_SERVICE_URL

**Error:**
```
pydantic_core._pydantic_core.ValidationError: 2 validation errors for Settings
YOLO_SERVICE_URL
  Extra inputs are not permitted [type=extra_forbidden, input_value='http://localhost:8010', input_type=str]
```

**Solution:**

The error occurs because `pydantic-settings` v2 is strict about extra fields. You need to add `YOLO_SERVICE_URL` to your Settings class.

Update `app/core/config.py` or `app/config.py`:

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Database
    DATABASE_URL: str
    
    # JWT
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # AWS
    AWS_ACCESS_KEY_ID: str
    AWS_SECRET_ACCESS_KEY: str
    AWS_REGION: str = "us-east-1"
    S3_BUCKET_NAME: str
    
    # NEW: YOLO Service
    YOLO_SERVICE_URL: str = "http://localhost:8010"
    YOLO_SERVICE_TIMEOUT: int = 300
    
    # Application
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    ALLOWED_ORIGINS: str = "http://localhost:3000"
    
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
```

---

### Issue 2: Do I Need openssl rand hex for Alembic?

**Answer: No, but you need it for SECRET_KEY**

**For SECRET_KEY (JWT tokens):**
```bash
# Generate a random secret key
openssl rand -hex 32

# Add to .env
SECRET_KEY=your-generated-key-here
```

**For Alembic:**
Alembic doesn't need a special key. It just needs your database connection.

---

## 🚀 Proper Migration Steps

### Step 1: Ensure Database Connection

Test your Supabase connection:

```bash
# Test with psql
psql "postgresql://postgres:[PASSWORD]@db.[PROJECT-ID].supabase.co:5432/postgres"

# If it works, you're good!
```

### Step 2: Generate Migration

```bash
cd annotation-backend-updated
source venv/bin/activate

# Generate migration for new model fields
alembic revision --autogenerate -m "add public flag and endpoint url to ml models"
```

**What this does:**
- Compares your models with database
- Creates a migration file
- Adds:
  - `is_public` column to `ml_models`
  - `endpoint_url` column to `ml_models`
  - `supported_operations` column to `ml_models`

### Step 3: Review Migration

Check the generated file in `alembic/versions/`:

```bash
ls -lt alembic/versions/
# Look for the newest file
```

Open it and verify it's adding the right columns.

### Step 4: Apply Migration

```bash
alembic upgrade head
```

This updates your database schema.

---

## 🔧 If Migration Fails

### Error: "Cannot import app.core.database"

**Fix:**
```bash
# Make sure you're in the right directory
cd annotation-backend-updated

# Activate venv
source venv/bin/activate

# Try again
alembic upgrade head
```

### Error: "ModuleNotFoundError: No module named 'pydantic_settings'"

**Fix:**
```bash
pip install pydantic-settings
```

### Error: "Target database is not up to date"

**Fix:**
```bash
# Check current version
alembic current

# See history
alembic history

# Upgrade
alembic upgrade head
```

### Error: "Column already exists"

**Fix:**

The migration was already applied. Check:

```bash
alembic current
```

If it shows the latest version, you're good!

---

## 📋 Complete Fresh Setup

If you're starting fresh with Supabase:

```bash
# 1. Activate venv
cd annotation-backend-updated
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure .env with Supabase connection
nano .env
# Add:
# DATABASE_URL=postgresql://postgres:[PASSWORD]@db.[PROJECT-ID].supabase.co:5432/postgres
# SECRET_KEY=your-generated-key-here
# YOLO_SERVICE_URL=http://localhost:8010

# 4. Initialize Alembic (if not done)
# alembic init alembic  # Skip if alembic/ folder exists

# 5. Run migrations
alembic upgrade head

# 6. Seed model
python seed_model.py

# 7. Start backend
uvicorn app.main:app --reload
```

---

## 🎯 What Each Command Does

### `alembic revision --autogenerate -m "message"`
- **Purpose:** Create a new migration file
- **When:** After changing models
- **What it does:** Compares your code with database, generates migration

### `alembic upgrade head`
- **Purpose:** Apply all pending migrations
- **When:** After creating migration or on fresh database
- **What it does:** Updates database schema

### `alembic current`
- **Purpose:** Show current migration version
- **When:** To check what's applied
- **What it does:** Shows current database version

### `alembic downgrade -1`
- **Purpose:** Undo last migration
- **When:** If migration went wrong
- **What it does:** Rolls back one version

---

## ✅ Verify Migration Worked

After running `alembic upgrade head`:

```bash
# Option 1: Check with psql
psql "your-connection-string" -c "\\d ml_models"

# Option 2: Start backend and check
uvicorn app.main:app --reload
# Visit http://localhost:8000/docs
# Try GET /api/v1/models/public
```

If you see models (or empty array), it worked!

---

## 🔑 SECRET_KEY vs DATABASE_URL

**SECRET_KEY:**
- **Purpose:** Sign JWT tokens
- **Generate with:** `openssl rand -hex 32`
- **Example:** `a1b2c3d4...` (64 characters)
- **Used for:** Authentication, not database

**DATABASE_URL:**
- **Purpose:** Connect to PostgreSQL
- **Get from:** Supabase dashboard
- **Example:** `postgresql://postgres:pass@db.xxx.supabase.co:5432/postgres`
- **Used for:** Database connections

**Both are required in `.env` but serve different purposes!**

---

## 📝 Summary

1. **SECRET_KEY** → Generate with `openssl rand -hex 32`
2. **DATABASE_URL** → Get from Supabase
3. **Alembic** → Doesn't need special key, just database connection
4. **Migration** → `alembic upgrade head` to apply changes
5. **Verify** → Check `/docs` endpoint or psql

---

## 🆘 Still Having Issues?

### Check These:

```bash
# 1. Is database reachable?
psql "your-database-url"

# 2. Are dependencies installed?
pip list | grep pydantic
pip list | grep alembic

# 3. Is .env correct?
cat .env | grep DATABASE_URL
cat .env | grep SECRET_KEY

# 4. What's the current migration?
alembic current

# 5. Any pending migrations?
alembic history
```

If all else fails:
1. Drop all tables (CAREFUL!)
2. Run `alembic upgrade head` fresh
3. Seed models

---

**Need more help? Check the error message and search for it in this guide!**

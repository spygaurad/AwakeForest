# Setup Checklist ✓

Use this checklist to get your backend running in 15 minutes.

## Prerequisites ☑️

- [ ] Python 3.10+ installed (`python --version`)
- [ ] PostgreSQL 14+ installed and running (`pg_isready`)
- [ ] AWS account with S3 access
- [ ] Git installed (optional, for version control)

## Quick Setup (5 minutes)

### Step 1: Environment Setup
- [ ] Navigate to project: `cd annotation-backend`
- [ ] Create virtual environment: `python -m venv venv`
- [ ] Activate virtual environment:
  - Linux/Mac: `source venv/bin/activate`
  - Windows: `venv\Scripts\activate`
- [ ] Install dependencies: `pip install -r requirements.txt`

### Step 2: Configuration
- [ ] Copy environment file: `cp .env.example .env`
- [ ] Generate SECRET_KEY: `openssl rand -hex 32`
- [ ] Edit `.env` file with your values:
  - [ ] `DATABASE_URL` - PostgreSQL connection string
  - [ ] `SECRET_KEY` - Your generated secret key
  - [ ] `AWS_ACCESS_KEY_ID` - Your AWS access key
  - [ ] `AWS_SECRET_ACCESS_KEY` - Your AWS secret key
  - [ ] `S3_BUCKET_NAME` - Your S3 bucket name
  - [ ] `ALLOWED_ORIGINS` - Your frontend URL

### Step 3: Database
- [ ] Create database: `createdb annotation_db`
- [ ] Run migrations: `alembic upgrade head`
- [ ] Verify: Database should have 6 tables

### Step 4: Start Server
- [ ] Run server: `uvicorn app.main:app --reload`
- [ ] Open browser: http://localhost:8000
- [ ] Check API docs: http://localhost:8000/docs
- [ ] Test health endpoint: http://localhost:8000/health

## Verification Tests (5 minutes)

### Test 1: Health Check
```bash
curl http://localhost:8000/health
# Expected: {"status": "healthy"}
```
- [ ] Health check passes

### Test 2: User Registration
```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"testpass123"}'
# Expected: User object with id and email
```
- [ ] Can register user

### Test 3: Login
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"testpass123"}'
# Expected: {"access_token": "...", "token_type": "bearer"}
```
- [ ] Can login and get token

### Test 4: Protected Endpoint
```bash
TOKEN="your-token-from-login"
curl http://localhost:8000/api/v1/projects \
  -H "Authorization: Bearer $TOKEN"
# Expected: Empty array [] (no projects yet)
```
- [ ] Can access protected endpoint

### Test 5: Create Project
```bash
curl -X POST http://localhost:8000/api/v1/projects \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Test Project","description":"My first project"}'
# Expected: Project object with id
```
- [ ] Can create project

## Docker Setup Alternative (2 minutes)

If you prefer Docker:

- [ ] Ensure Docker and Docker Compose are installed
- [ ] Copy `.env.example` to `.env` and configure
- [ ] Run: `docker-compose up -d`
- [ ] Check logs: `docker-compose logs -f backend`
- [ ] Access API: http://localhost:8000

## Troubleshooting Checklist

### Database Issues
- [ ] PostgreSQL is running: `pg_isready`
- [ ] Database exists: `psql -l | grep annotation_db`
- [ ] Can connect: `psql $DATABASE_URL`
- [ ] Migrations applied: `alembic current`

### Python Issues
- [ ] Virtual environment activated (should see `(venv)` in prompt)
- [ ] Dependencies installed: `pip list | grep fastapi`
- [ ] No import errors when running: `python -c "import app.main"`

### AWS/S3 Issues
- [ ] AWS credentials are correct
- [ ] S3 bucket exists and is accessible
- [ ] IAM permissions include: s3:PutObject, s3:GetObject, s3:DeleteObject
- [ ] Bucket region matches AWS_REGION in `.env`

### Port Issues
- [ ] Port 8000 is not in use: `lsof -i :8000` (Unix) or `netstat -an | find "8000"` (Windows)
- [ ] Try alternative port: `uvicorn app.main:app --port 8001`

## Post-Setup Configuration

### Customize for Your Use Case
- [ ] Review `app/models/` and adjust fields as needed
- [ ] Update `app/schemas/` with your validation rules
- [ ] Add your annotation class labels
- [ ] Customize project metadata fields

### Add Your ML Models
- [ ] Upload model weights to S3
- [ ] Register model via API or database
- [ ] Implement inference logic in `app/api/v1/endpoints/predictions.py`
- [ ] Test prediction endpoint

### Production Preparation
- [ ] Set `DEBUG=False` in production `.env`
- [ ] Use strong `SECRET_KEY` (not the example one)
- [ ] Configure proper CORS origins (not `*`)
- [ ] Set up SSL/HTTPS
- [ ] Configure database connection pooling
- [ ] Set up logging and monitoring
- [ ] Configure automated backups

## Optional Enhancements

### Development Tools
- [ ] Install dev dependencies: `pip install black isort flake8 mypy`
- [ ] Set up pre-commit hooks
- [ ] Configure IDE (VSCode, PyCharm)

### Testing
- [ ] Run existing tests: `pytest`
- [ ] Add more test cases
- [ ] Set up test coverage: `pytest --cov`

### Documentation
- [ ] Review API documentation at `/docs`
- [ ] Customize OpenAPI description in `app/main.py`
- [ ] Add your own usage examples

## Integration Checklist

### Frontend Integration
- [ ] Note API URL: `http://localhost:8000/api/v1`
- [ ] Implement auth flow (register/login)
- [ ] Store JWT token in frontend
- [ ] Add Authorization header to requests
- [ ] Handle 401 errors (token expired)

### S3 Integration
- [ ] Test image upload via API
- [ ] Verify files appear in S3 bucket
- [ ] Test presigned URL generation
- [ ] Configure appropriate expiration times

### Database
- [ ] Set up regular backups
- [ ] Configure connection limits
- [ ] Set up monitoring
- [ ] Plan for scaling (read replicas, etc.)

## Success Criteria ✓

You're ready when:
- [ ] Server starts without errors
- [ ] Can register and login users
- [ ] Can create projects
- [ ] Can upload images to S3
- [ ] Can create annotations
- [ ] Database has correct schema
- [ ] API documentation is accessible
- [ ] All test endpoints work

## Next Steps

After completing this checklist:

1. **Read Documentation**
   - [ ] README.md - Full guide
   - [ ] API_EXAMPLES.md - Usage patterns
   - [ ] DATABASE_SCHEMA.md - Data structure

2. **Try Complete Workflow**
   - [ ] Register user
   - [ ] Create project
   - [ ] Upload image
   - [ ] Create annotation
   - [ ] Register ML model
   - [ ] Run prediction

3. **Customize**
   - [ ] Add your annotation classes
   - [ ] Implement ML inference
   - [ ] Add business logic
   - [ ] Extend API as needed

4. **Deploy**
   - [ ] Choose hosting (AWS, GCP, Azure, etc.)
   - [ ] Set up production database
   - [ ] Configure environment variables
   - [ ] Set up CI/CD pipeline

## Support Resources

- **Interactive API Docs**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **FastAPI Docs**: https://fastapi.tiangolo.com
- **SQLAlchemy Docs**: https://docs.sqlalchemy.org

## Time Estimate

- Quick Setup: 5 minutes
- Verification: 5 minutes
- Customization: 1-2 hours
- ML Integration: 2-4 hours
- Production Deploy: 2-4 hours

---

**🎉 Congratulations!** Once you've checked all the boxes above, your annotation tool backend is ready to use!

**Need help?** Review the troubleshooting section or check the detailed documentation files.

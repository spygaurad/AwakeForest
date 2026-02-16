from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging
import os

from app.config import settings
from app.api.v1.router import api_router
from app.api.v1.endpoints.ml_models import public_router
from app.core.database import init_postgis

# TiTiler imports
from titiler.core.factory import TilerFactory
from titiler.core.errors import DEFAULT_STATUS_CODES, add_exception_handlers

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    # Startup
    logger.info("🚀 Starting GeoMind API...")
    
    # Initialize PostGIS
    try:
        init_postgis()
        logger.info("✅ PostGIS extension enabled")
    except Exception as e:
        logger.warning(f"⚠️  PostGIS initialization failed: {e}")
    
    # Configure boto3 for TiTiler to use MinIO/S3
    os.environ["AWS_ACCESS_KEY_ID"] = settings.AWS_ACCESS_KEY_ID
    os.environ["AWS_SECRET_ACCESS_KEY"] = settings.AWS_SECRET_ACCESS_KEY
    
    if settings.ENVIRONMENT == "development":
        # MinIO-specific settings
        endpoint = os.getenv("AWS_ENDPOINT_URL", "http://127.0.0.1:9100")
        # os.environ["AWS_S3_ENDPOINT"] = endpoint
        os.environ["AWS_S3_ENDPOINT"] = endpoint.replace("http://", "").replace("https://", "")

        os.environ["AWS_HTTPS"] = "NO"
        os.environ["AWS_VIRTUAL_HOSTING"] = "FALSE"

        # os.environ["GDAL_DISABLE_READDIR_ON_OPEN"] = "EMPTY_DIR"
        logger.info(f"✅ MinIO configured at {endpoint}")
    else:
        logger.info(f"✅ AWS S3 configured in {settings.AWS_REGION}")
    
    logger.info("✅ TiTiler enabled for COG streaming")
    
    yield
    
    # Shutdown
    logger.info("👋 Shutting down GeoMind API...")


# Initialize FastAPI app
app = FastAPI(
    title="GeoMind API",
    description="Backend API for GeoMind with COG streaming",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routers
app.include_router(api_router, prefix="/api/v1")
app.include_router(public_router, prefix="/api/v1/public")

# TiTiler for COG streaming
cog = TilerFactory(router_prefix="/cog")
app.include_router(cog.router, prefix="/cog", tags=["Cloud Optimized GeoTIFF"])
add_exception_handlers(app, DEFAULT_STATUS_CODES)


@app.get("/")
def root():
    """Root endpoint with API information"""
    return {
        "title": "GeoMind Annotation Tool API",
        "version": "1.0.0",
        "environment": settings.ENVIRONMENT,
        "endpoints": {
            "api_docs": "/docs",
            "api_v1": "/api/v1",
            "health": "/health",
            "cog_info": "/cog/info?url=s3://bucket/file.tif",
            "cog_tiles": "/cog/tiles/{z}/{x}/{y}?url=s3://bucket/file.tif",
            "cog_preview": "/cog/preview.png?url=s3://bucket/file.tif&max_size=512",
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "environment": settings.ENVIRONMENT,
        "storage": "MinIO" if settings.ENVIRONMENT == "development" else "AWS S3"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8011,
        reload=settings.DEBUG
    )
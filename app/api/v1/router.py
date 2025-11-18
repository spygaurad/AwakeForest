from fastapi import APIRouter

from app.api.v1.endpoints import auth, users, organizations, projects, datasets, annotations, ml_models, predictions, storage, inference

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(inference.router, prefix="/inference", tags=["inference"])
api_router.include_router(organizations.router, prefix="/organizations", tags=["organizations"])
api_router.include_router(projects.router, prefix="/projects", tags=["projects"])

api_router.include_router(datasets.router, prefix="/datasets", tags=["datasets"])
api_router.include_router(annotations.router, prefix="/datasets", tags=["annotations"])
# api_router.include_router(annotations.router, prefix="/annotate", tags=["annotations"])


api_router.include_router(ml_models.router, prefix="/ml-models", tags=["ml-models"])
api_router.include_router(predictions.router, prefix="/predictions", tags=["predictions"])

api_router.include_router(storage.router, prefix="/storage", tags=["storage"])

from pydantic_settings import BaseSettings
from typing import List, Optional
from dotenv import load_dotenv

load_dotenv()

class Settings(BaseSettings):
    # ------------------ Database ------------------
    DATABASE_URL: str

    # ------------------ JWT ------------------
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # ------------------ AWS S3 / MinIO ------------------
    AWS_ACCESS_KEY_ID: str
    AWS_SECRET_ACCESS_KEY: str
    AWS_REGION: str = "us-east-1"
    AWS_ENDPOINT_URL: Optional[str] = None

    # ------------------ Application ------------------
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    # ------------------ File Upload ------------------
    MAX_UPLOAD_SIZE: int = 104857600

    # ------------------ Auth Cookie Config ------------------
    AUTH_COOKIE_NAME: str = "access_token"
    AUTH_COOKIE_SECURE: bool = False
    AUTH_COOKIE_SAMESITE: str = "lax"
    AUTH_COOKIE_DOMAIN: Optional[str] = None
    FRONTEND_ORIGIN: Optional[str] = "http://localhost:3000"
    BACKEND_ORIGIN: Optional[str] = "http://localhost:8011"

    # ------------------ Helpers ------------------
    @property
    def allowed_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",")]

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
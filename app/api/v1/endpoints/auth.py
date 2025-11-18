from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy.orm import Session
from datetime import timedelta

from app.core.database import get_db
from app.core.security import verify_password, get_password_hash, create_access_token
from app.models.user import User
from app.schemas.auth import Login, Signup, Token
from app.config import settings

router = APIRouter()

COOKIE_NAME = "access_token"  # keep one place to avoid typos

def _set_auth_cookie(response: Response, token: str, max_age_seconds: int) -> None:
    # Dev on HTTP localhost:
    # - secure=False
    # - samesite="lax" (don’t use "none" unless HTTPS + secure=True)
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=max_age_seconds,
        path="/",
        # domain="localhost",  # optional; omit unless you know you need it
    )

@router.post("/signup", response_model=Token)
def signup(user_data: Signup, response: Response, db: Session = Depends(get_db)):
    """Register a new user and set auth cookie."""
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    user = User(
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),
        full_name=user_data.full_name,  # ensure your schema uses full_name
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(data={"sub": str(user.id)}, expires_delta=access_token_expires)

    _set_auth_cookie(response, access_token, max_age_seconds=int(access_token_expires.total_seconds()))
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/login", response_model=Token)
def login(credentials: Login, response: Response, db: Session = Depends(get_db)):
    """Login user and set auth cookie."""
    user = db.query(User).filter(User.email == credentials.email).first()

    if not user or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user",
        )

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(data={"sub": str(user.id)}, expires_delta=access_token_expires)

    # 🔧 Fix: use the correct variable name
    _set_auth_cookie(response, access_token, max_age_seconds=int(access_token_expires.total_seconds()))
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/logout")
def logout(response: Response):
    """Log out the current user by clearing the auth cookie."""
    response.delete_cookie(
        key=COOKIE_NAME,
        path="/",
        # domain="localhost",  # optional; use only if you set it on login
    )
    return {"detail": "Logged out successfully"}


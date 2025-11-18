import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.core.database import Base, get_db
from app.models.user import User
from app.models.organization import Organization, OrganizationMember, OrganizationRole
from app.core.security import get_password_hash, create_access_token

# Test database URL (in-memory SQLite)
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db():
    """Create a fresh database for each test"""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db):
    """Create test client with database dependency override"""
    def override_get_db():
        try:
            yield db
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def test_user(db):
    """Create a test user"""
    user = User(
        email="test@example.com",
        hashed_password=get_password_hash("testpassword123"),
        full_name="Test User",
        is_active=True
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def test_user_token(test_user):
    """Generate JWT token for test user"""
    token = create_access_token(data={"sub": str(test_user.id)})
    return token


@pytest.fixture
def auth_headers(test_user_token):
    """Authorization headers with test user token"""
    return {"Authorization": f"Bearer {test_user_token}"}


@pytest.fixture
def test_organization(db, test_user):
    """Create a test organization with test user as owner"""
    org = Organization(
        name="Test Organization",
        created_by=test_user.id
    )
    db.add(org)
    db.flush()
    
    member = OrganizationMember(
        organization_id=org.id,
        user_id=test_user.id,
        role=OrganizationRole.OWNER
    )
    db.add(member)
    db.commit()
    db.refresh(org)
    return org


@pytest.fixture
def second_user(db):
    """Create a second test user"""
    user = User(
        email="user2@example.com",
        hashed_password=get_password_hash("password456"),
        full_name="Second User",
        is_active=True
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
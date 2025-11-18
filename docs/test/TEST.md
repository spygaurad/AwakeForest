# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/api/v1/test_auth.py

# Run specific test
pytest tests/api/v1/test_auth.py::test_signup_success

# Run with verbose output
pytest -v

# Run and stop on first failure
pytest -x
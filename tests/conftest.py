"""Select the test database BEFORE any app imports, independent of test order."""

import os

# No suite should fall through to the user's historical database or credentials.
os.environ["ULCS_DATABASE_URL"] = "sqlite:///:memory:"
os.environ["ULCS_ENV"] = "development"
os.environ["ULCS_SEED_ADMIN"] = "true"
os.environ["ULCS_ADMIN_EMAIL"] = "admin@ulcersshield.local"
os.environ["ULCS_ADMIN_PASSWORD"] = "test-password-only"
os.environ["ULCS_JWT_SECRET"] = "test-secret-only"
os.environ["ULCS_CORS_ORIGINS"] = '["http://localhost:5173","http://127.0.0.1:5173"]'
os.environ["ULCS_SIMULATION_ENABLED"] = "true"

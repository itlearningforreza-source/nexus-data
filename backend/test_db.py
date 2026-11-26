import sys
sys.path.insert(0, ".")
from app.core.config import settings
from app.core.database import init_db
init_db()
print("Database initialized successfully")
print(f"ENV: {settings.ENV}")
print(f"DATABASE_URL: {settings.DATABASE_URL}")

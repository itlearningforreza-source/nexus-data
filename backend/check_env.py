import sys
sys.path.insert(0, ".")
from app.core.config import settings
print("ENV:", settings.ENV)
print("DEBUG:", settings.DEBUG)
print("DATABASE_URL:", settings.DATABASE_URL)
print("CORS_ORIGINS:", settings.CORS_ORIGINS)
print("SECRET_KEY:", settings.SECRET_KEY[:10] + "...")
print("JWT_SECRET:", settings.JWT_SECRET[:10] + "...")
print("WORKER_INLINE:", settings.WORKER_INLINE)

import sys
sys.path.insert(0, ".")
import main
from app.core.config import settings
print("App loaded successfully")
print(f"ENV: {settings.ENV}")
print(f"DEBUG: {settings.DEBUG}")
print(f"API docs: /api/v1/docs")
print(f"Health: /health")
print(f"Ready: /ready")
print(f"Live: /live")

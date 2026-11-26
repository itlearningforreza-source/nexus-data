import sys
sys.path.insert(0, ".")
from app.core.config import settings
print(settings.validate_production())

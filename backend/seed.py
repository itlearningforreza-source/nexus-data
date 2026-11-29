from __future__ import annotations

import sys

sys.path.insert(0, ".")

from app.core.database import SessionLocal, init_db  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import User  # noqa: E402


def main() -> None:
    """Development-only seed. NOT for production.

    Creates a demo user with a password taken from SEED_DEMO_PASSWORD or a
    randomly generated one (printed once). Never commits a known password.
    """
    import os
    import secrets
    if os.getenv("ENV", "development").lower() == "production":
        print("Refusing to seed demo user in production.")
        return
    init_db()
    db = SessionLocal()
    email = os.getenv("SEED_DEMO_EMAIL", "demo@nexus.local")
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        print(f"Demo user {email} already exists.")
    else:
        password = os.getenv("SEED_DEMO_PASSWORD") or secrets.token_urlsafe(16)
        user = User(email=email, name="Demo Analyst", password_hash=hash_password(password))
        db.add(user)
        db.commit()
        print(f"Created demo user: {email}")
        print(f"Generated password (save it now; not stored in plaintext): {password}")
    db.close()


if __name__ == "__main__":
    main()
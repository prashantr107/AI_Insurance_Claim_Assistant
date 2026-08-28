"""
seed_manager.py — Create a manager account directly in the database.

Usage:
    python seed_manager.py --name "John Smith" --email "manager@example.com" --password "securepassword"

Run this script from the backend directory with the virtual environment activated:
    .\\venv\\Scripts\\activate
    python seed_manager.py --name "Admin" --email "admin@insurance.com" --password "changeme123"
"""

import argparse
import sys
import os

# Ensure the backend directory is on the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import SessionLocal, engine, Base
from models import models
from utils.auth import get_password_hash

def create_manager(name: str, email: str, password: str):
    # Make sure tables exist
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        existing = db.query(models.User).filter(models.User.email == email).first()
        if existing:
            if existing.role == "manager":
                print(f"[INFO] Manager with email '{email}' already exists. No changes made.")
            else:
                print(f"[WARNING] A user with email '{email}' already exists as role='{existing.role}'. Upgrading to manager.")
                existing.role = "manager"
                db.commit()
                print(f"[OK] User '{email}' upgraded to manager.")
            return

        hashed = get_password_hash(password)
        manager = models.User(
            name=name,
            email=email,
            password_hash=hashed,
            role="manager",
        )
        db.add(manager)
        db.commit()
        db.refresh(manager)
        print(f"[OK] Manager account created successfully!")
        print(f"     Name  : {manager.name}")
        print(f"     Email : {manager.email}")
        print(f"     Role  : {manager.role}")
        print(f"     ID    : {manager.id}")
    except Exception as e:
        db.rollback()
        print(f"[ERROR] Failed to create manager: {e}")
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed a manager account into the database.")
    parser.add_argument("--name",     required=True, help="Full name of the manager")
    parser.add_argument("--email",    required=True, help="Email address (used for login)")
    parser.add_argument("--password", required=True, help="Plain-text password (will be hashed)")
    args = parser.parse_args()

    create_manager(args.name, args.email, args.password)

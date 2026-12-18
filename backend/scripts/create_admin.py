"""
Create a platform ADMIN account (admins can't sign up through the API on purpose).

Usage (from backend/, venv active):
    python -m scripts.create_admin admin2@example.com "Second Admin"
    python -m scripts.create_admin someone@example.com --promote   # make an existing user an admin

The password is asked interactively so it never ends up in shell history.
"""

import argparse
import asyncio
import getpass
import sys

from pydantic import ValidationError
from sqlalchemy import select

from app.core.exceptions import ConflictError
from app.db.session import AsyncSessionLocal, engine
from app.models import User
from app.models.enums import UserRole
from app.schemas.auth import RegisterRequest
from app.services import auth_service


def ask_for_password() -> str:
    password = getpass.getpass("Password (min 8 characters): ")
    if password != getpass.getpass("Repeat password: "):
        sys.exit("Passwords do not match.")
    return password


async def promote_existing_user(email: str) -> None:
    async with AsyncSessionLocal() as session:
        user = await session.scalar(select(User).where(User.email == email))
        if user is None:
            sys.exit(f"No user with email {email}.")
        if user.role == UserRole.ADMIN:
            print(f"{email} is already an admin.")
            return
        previous_role = user.role
        user.role = UserRole.ADMIN
        await session.commit()
        print(f"Promoted {email} from {previous_role.value} to ADMIN.")


async def create_new_admin(email: str, full_name: str) -> None:
    try:
        registration = RegisterRequest(email=email, full_name=full_name, password=ask_for_password())
    except ValidationError as error:
        sys.exit(f"Invalid input:\n{error}")

    async with AsyncSessionLocal() as session:
        try:
            await auth_service.register_user(session, registration, role=UserRole.ADMIN)
        except ConflictError:
            sys.exit(f"{email} already exists. Use --promote to make that account an admin.")
    print(f"Created admin {email}.")


async def main() -> None:
    parser = argparse.ArgumentParser(description="Create or promote a platform admin.")
    parser.add_argument("email")
    parser.add_argument("full_name", nargs="?", help="required when creating a new admin")
    parser.add_argument("--promote", action="store_true", help="make an existing user an admin instead")
    args = parser.parse_args()
    if not args.promote and not args.full_name:
        parser.error("full_name is required when creating a new admin")

    try:
        if args.promote:
            await promote_existing_user(args.email)
        else:
            await create_new_admin(args.email, args.full_name)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

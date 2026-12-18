"""
Import every ORM model here so `Base.metadata` knows about all tables.
Alembic's env.py imports this package to autogenerate migrations.
"""

from app.db.base import Base

__all__ = ["Base"]

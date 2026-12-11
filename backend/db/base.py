import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


def get_database_url() -> str:
    return os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://tensorstruct:tensorstruct_dev@localhost:5432/tensorstruct",
    )


def get_engine(url: str | None = None):
    return create_engine(url or get_database_url(), pool_pre_ping=True)


def get_session_maker(url: str | None = None):
    return sessionmaker(bind=get_engine(url), autoflush=False, expire_on_commit=False)

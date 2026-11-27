
from pathlib import Path

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
)
from sqlalchemy.orm import DeclarativeBase


# Store database inside the backend folder
BASE_DIR = Path(__file__).resolve().parents[2]
DATABASE_PATH = BASE_DIR / "weather_history.db"

DATABASE_URL = f"sqlite+aiosqlite:///{DATABASE_PATH.as_posix()}"


# Create async database engine
engine = create_async_engine(
    DATABASE_URL,
    echo=False,
)


# Create session factory
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,
)


# Base class for database models
class Base(DeclarativeBase):
    pass


# Create database tables
async def create_tables():
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


# Close database connection when application stops
async def close_database():
    await engine.dispose()

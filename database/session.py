from __future__ import annotations

from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from config import Settings
from database.models import Base


_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


async def init_database(settings: Settings) -> None:
    global _engine, _session_factory

    if settings.database_url.startswith("sqlite+aiosqlite:///./"):
        relative_path = settings.database_url.removeprefix("sqlite+aiosqlite:///./")
        absolute_path = settings.base_dir / relative_path
        absolute_path.parent.mkdir(parents=True, exist_ok=True)
        database_url = f"sqlite+aiosqlite:///{absolute_path.as_posix()}"
    else:
        database_url = settings.database_url

    _engine = create_async_engine(database_url, future=True)
    _session_factory = async_sessionmaker(_engine, expire_on_commit=False, class_=AsyncSession)

    async with _engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    if _session_factory is None:
        raise RuntimeError("База данных ещё не инициализирована")
    return _session_factory


async def dispose_database() -> None:
    if _engine is not None:
        await _engine.dispose()

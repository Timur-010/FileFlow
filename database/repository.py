from __future__ import annotations

from sqlalchemy import select

from database.models import Operation, User
from database.session import get_session_factory


async def get_or_create_user(
    telegram_id: int,
    username: str | None,
    full_name: str | None,
) -> User:
    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()

        if user is None:
            user = User(telegram_id=telegram_id, username=username, full_name=full_name)
            session.add(user)
        else:
            user.username = username
            user.full_name = full_name

        await session.commit()
        await session.refresh(user)
        return user


async def get_user(telegram_id: int) -> User | None:
    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        return result.scalar_one_or_none()


async def record_operation(
    telegram_id: int,
    operation: str,
    source_format: str,
    target_format: str | None,
    success: bool,
) -> None:
    factory = get_session_factory()
    async with factory() as session:
        session.add(
            Operation(
                telegram_id=telegram_id,
                operation=operation,
                source_format=source_format,
                target_format=target_format,
                success=success,
            )
        )

        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        if user is not None:
            user.processed_files_count += 1
            if success:
                user.conversions_count += 1

        await session.commit()

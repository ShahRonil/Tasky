from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task import Task, User


async def get_or_create_user(db: AsyncSession, user_id: str, email: str | None = None) -> User:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user:
        return user

    user = User(id=user_id, email=email or f"{user_id}@placeholder.local")
    db.add(user)
    await db.flush()
    return user

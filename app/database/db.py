
from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)

from app.database.base import Base
from app.models.request import ChatRequests


DATABASE_URL = "sqlite+aiosqlite:///requests.db"

engine = create_async_engine(
    url=DATABASE_URL,
    echo=False,
)

async_session = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_user_requests(
    ip_address: str,
    skip: int = 0,
    limit: int = 10,
) -> list[ChatRequests]:
    async with async_session() as session:
        query = (
            select(ChatRequests)
            .where(ChatRequests.ip_address == ip_address)
            .order_by(ChatRequests.id.desc())
            .offset(skip)
            .limit(limit)
        )

        result = await session.execute(query)

        return list(result.scalars().all())


async def add_request_data(
    ip_address: str,
    prompt: str,
    response: str,
) -> None:
    async with async_session() as session:
        new_request = ChatRequests(
            ip_address=ip_address,
            prompt=prompt,
            response=response,
        )

        session.add(new_request)
        await session.commit()

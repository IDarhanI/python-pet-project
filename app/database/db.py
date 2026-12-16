from sqlalchemy import select
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import config_obj
from app.models.request import ChatRequests
from app.models.user import User

engine = create_async_engine(
    url=config_obj.database_url,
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


async def get_user_by_username(username: str) -> User | None:
    async with async_session() as session:
        query = select(User).where(User.username == username)
        result = await session.execute(query)
        return result.scalar_one_or_none()


async def create_user(username: str, hashed_password: str) -> User:
    async with async_session() as session:
        user = User(username=username, hashed_password=hashed_password)
        session.add(user)
        await session.commit()
        # После commit объект не знает свой id — перечитываем его из БД
        await session.refresh(user)
        return user


async def get_user_by_id(user_id: int) -> User | None:
    async with async_session() as session:
        query = select(User).where(User.id == user_id)
        result = await session.execute(query)
        return result.scalar_one_or_none()

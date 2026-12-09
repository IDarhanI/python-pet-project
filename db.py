from sqlalchemy import String, select
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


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


class Base(DeclarativeBase):
    pass


class ChatRequests(Base):
    __tablename__ = "chat_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    ip_address: Mapped[str] = mapped_column(String, index=True)
    prompt: Mapped[str] = mapped_column(String)
    response: Mapped[str] = mapped_column(String)


async def get_user_requests(
    ip_address: str,
) -> list[ChatRequests]:
    async with async_session() as session:
        query = select(ChatRequests).where(
            ChatRequests.ip_address == ip_address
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

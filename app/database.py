from infrastructure.settings import DatabaseSettings
from urllib.parse import quote_plus

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine
from sqlalchemy.sql import text
from abc import ABC, abstractmethod
import structlog

log = structlog.get_logger()


def get_engine_and_session_maker(
    db_settings: DatabaseSettings,
) -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    encoded_password: str = quote_plus(db_settings.password.get_secret_value())

    db_uri: str = (
        f"{db_settings.driver}://{db_settings.user}:{encoded_password}@"
        f"{db_settings.host}:{db_settings.port}/{db_settings.database}"
    )

    engine_async: AsyncEngine = create_async_engine(
        url=db_uri, echo=False, pool_size=db_settings.pool_size
    )

    return engine_async, async_sessionmaker(
        bind=engine_async,
        expire_on_commit=False,
    )


class IHealthRepository(ABC):
    @abstractmethod
    async def get_health(self) -> bool:
        pass


class MySQLHealthRepository(IHealthRepository, AsyncSession):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_health(self) -> bool:
        ok = False
        try:
            result = await self.session.execute(text("SELECT 1"))
            ok = result.scalar() == 1
        except Exception as e:
            log.error("Health check failed", error=str(e))

        return ok

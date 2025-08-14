from typing import Annotated
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Query, status, HTTPException
from pydantic import BaseModel

from app.database import (
    IHealthRepository,
    MySQLHealthRepository,
    get_engine_and_session_maker,
)
from app.ec2_manager import AsyncBoto3EC2Manager, GetEC2InstanceRequest, IEC2Manager
from app.middlewares import StructLogMiddleware
from infrastructure.logging.logging_config import FastAPIStructLogger, configure_logging
from infrastructure.settings import global_settings
from asgi_correlation_id import CorrelationIdMiddleware
from mypy_boto3_ec2.type_defs import InstanceTypeDef


log = FastAPIStructLogger()

configure_logging(global_settings.logging)

engine = None
async_session_maker = None
async_ec2_manager = None


async def get_health_repository():
    if async_session_maker is None:
        log.error("Database session maker not available")
        raise RuntimeError("Database not initialized")
    async with async_session_maker() as session:
        return MySQLHealthRepository(session)


async def get_ec2_manager():
    if async_ec2_manager is None:
        log.error("EC2 Manager not initialized")
        raise RuntimeError("EC2 Manager not initialized")

    return async_ec2_manager


HealthRepositoryDep = Annotated[IHealthRepository, Depends(get_health_repository)]
EC2ManagerDep = Annotated[IEC2Manager, Depends(get_ec2_manager)]


class HealthCheckResponse(BaseModel):
    healthy: bool


class GetEC2InstancesResponse(BaseModel):
    instances: list[InstanceTypeDef]


@asynccontextmanager
async def lifespan(app: FastAPI):
    global engine, async_session_maker, async_ec2_manager

    # Startup
    try:
        engine, async_session_maker = get_engine_and_session_maker(
            global_settings.database
        )
        log.info("Database connection initialized successfully")

        async_ec2_manager = AsyncBoto3EC2Manager(global_settings.aws)
        log.info("EC2 Manager initialized successfully")
    except Exception as e:
        log.error("Failed to initialize database connection", error=str(e))
        engine = None
        async_session_maker = None

    yield

    # Shutdown
    if engine:
        log.info("Closing database connection")
        await engine.dispose()


app = FastAPI(root_path=global_settings.http.prefix, lifespan=lifespan)


@app.get("/healthz", status_code=status.HTTP_200_OK)
async def health_check(health_repository: HealthRepositoryDep) -> HealthCheckResponse:
    ok = await health_repository.get_health()
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service is not healthy",
        )
    return HealthCheckResponse(healthy=ok)


@app.get("/v1/ec2", status_code=status.HTTP_200_OK)
async def get_ec2_instances(
    ec2_manager: EC2ManagerDep, request_filters: Annotated[GetEC2InstanceRequest, Query()]
) -> GetEC2InstancesResponse:
    instances = await ec2_manager.get_instances(request_filters)
    return GetEC2InstancesResponse(instances=instances)


app.add_middleware(StructLogMiddleware)
app.add_middleware(CorrelationIdMiddleware)

if __name__ == "__main__":
    import uvicorn

    log.info(
        "Starting application...",
        port=global_settings.http.port,
        host=global_settings.http.host,
    )

    uvicorn.run(
        app="app.main:app",
        host=str(global_settings.http.host),
        port=global_settings.http.port,
        log_level=global_settings.http.log_level,
        reload=global_settings.http.reload,
        proxy_headers=True,
    )

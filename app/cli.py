import asyncio
from app.database import (
    get_engine_and_session_maker,
)
from app.ec2_manager import AsyncBoto3EC2Manager, GetEC2InstanceRequest
from infrastructure.logging.logging_config import configure_logging
from infrastructure.settings import create_settings
import structlog

settings = create_settings(enable_cli=True)

configure_logging(settings.logging)

log = structlog.get_logger()


async def main():
    """Main async function to handle EC2 instance collection."""
    engine = None
    async_ec2_manager = None

    try:
        # Initialize database connection
        engine, async_session_maker = get_engine_and_session_maker(settings.database)
        log.info("Database connection initialized successfully")

        # Initialize EC2 Manager
        async_ec2_manager = AsyncBoto3EC2Manager(settings.aws)
        log.info("EC2 Manager initialized successfully")

        # Create request and get EC2 instances
        req = GetEC2InstanceRequest(instances_type=settings.cli.ec2_filter)
        resp = await async_ec2_manager.get_instances(req)
        log.info("EC2 Instances retrieved", instances=resp)

    except Exception as e:
        log.error("Failed to retrieve EC2 instances", error=str(e))
        raise
    finally:
        # Clean up resources
        if engine:
            log.info("Closing database connection")
            await engine.dispose()


if __name__ == "__main__":
    log.info(
        "Starting application with settings",
        settings=settings.model_dump_json(),
    )
    
    # Run the async main function
    asyncio.run(main())

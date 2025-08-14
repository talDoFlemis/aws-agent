import boto3
from pydantic import BaseModel, Field
from typing import Optional, List, cast
from abc import ABC, abstractmethod
from mypy_boto3_ec2 import EC2Client
from mypy_boto3_ec2.type_defs import InstanceTypeDef, FilterTypeDef
from mypy_boto3_sts import STSClient
from mypy_boto3_sts.type_defs import CredentialsTypeDef
import structlog
from infrastructure.settings import AWSSettings, TargetRoleSettings
import asyncio
from datetime import datetime, timedelta

log = structlog.get_logger()


class GetEC2InstanceRequest(BaseModel):
    instances_type: Optional[List[str]] = Field(
        default=None,
        description="Type of EC2 instances to filter by, e.g., 't1.*' for all t1 instances.",
    )


class IEC2Manager(ABC):
    @abstractmethod
    async def get_instances(
        self, request: GetEC2InstanceRequest
    ) -> List[InstanceTypeDef]:
        pass


class AsyncBoto3EC2Manager(IEC2Manager):
    def __init__(self, aws_settings: AWSSettings):
        self.aws_settings = aws_settings
        self.assumed_roles: dict[str, CredentialsTypeDef] = {}
        self.expiration_threshold = timedelta(
            seconds=aws_settings.expiration_threshold_in_seconds
        )

    async def get_instances(
        self, request: GetEC2InstanceRequest
    ) -> List[InstanceTypeDef]:
        filters: List[FilterTypeDef] = []

        if request.instances_type:
            log.debug(
                "Filtering EC2 instances by type", instance_type=request.instances_type
            )
            filters.append({"Name": "instance-type", "Values": request.instances_type})

        tasks = [
            self.__get_instances_for_role(role, filters)
            for role in self.aws_settings.target_roles
        ]

        try:
            results = await asyncio.gather(*tasks, return_exceptions=True)
        except Exception as e:
            log.error("Error gathering instances from roles", error=str(e))
            raise

        instances: list[InstanceTypeDef] = []

        for i, result in enumerate(results):
            if isinstance(result, Exception):
                role_arn = self.aws_settings.target_roles[i].role_arn
                log.error(
                    "Failed to get instances for role", role=role_arn, error=str(result)
                )
                # Continue with other roles instead of failing completely
                continue

            instances.extend(cast(List[InstanceTypeDef], result))

        log.debug("Found EC2 instances", count=len(instances))

        return instances

    async def __get_instances_for_role(
        self, role: TargetRoleSettings, filters: List[FilterTypeDef]
    ) -> List[InstanceTypeDef]:
        log.info("Getting EC2 instances for role", role=role.role_arn)

        client = await self.__get_ec2_client_for_role(role)

        log.info("Describing EC2 instances for role", role=role.role_arn)

        try:
            resp = client.describe_instances(Filters=filters)
        except Exception as e:
            log.error("Error describing EC2 instances", error=str(e))
            raise

        reservations = resp.get("Reservations", [])

        instances = []

        for reservation in reservations:
            instances.extend(reservation.get("Instances", []))

        log.debug(
            "Found EC2 instances for role", role=role.role_arn, count=len(instances)
        )
        return instances

    async def __get_ec2_client_for_role(self, role: TargetRoleSettings) -> EC2Client:
        log.info("Getting EC2 client for role", role=role.role_arn)

        cached_role = self.assumed_roles.get(role.role_arn)

        log.debug("Checking cached credentials for role", role=role.role_arn)

        if (
            not self.aws_settings.always_refresh_sts
            and cached_role
            # TODO: check for the TZ that this cached role has
            and cached_role["Expiration"] > datetime.now() + self.expiration_threshold
        ):
            log.debug("Using cached credentials for role", role=role.role_arn)
            creds = cached_role
        else:
            log.debug(
                "Cached credentials are missing or expired, assuming new role",
                role=role.role_arn,
            )
            creds = await self.__get_credentials_from_role(role)

        try:
            ec2_client = boto3.client(
                "ec2",
                region_name=role.region,
                aws_access_key_id=creds["AccessKeyId"],
                aws_secret_access_key=creds["SecretAccessKey"],
                aws_session_token=creds["SessionToken"],
            )
        except Exception as e:
            log.error("Error creating EC2 client", error=str(e))
            raise

        return ec2_client

    async def __get_credentials_from_role(
        self, role: TargetRoleSettings
    ) -> CredentialsTypeDef:
        log.info("Assuming role", role=role.role_arn)

        sts_client: STSClient

        log.info("Checking for access key or use environment credentials")
        if role.access_key:
            sts_client = boto3.client(
                "sts",
                region_name=role.region,
                aws_account_id=role.account_id,
                aws_access_key_id=role.access_key.get_secret_value(),
                aws_secret_access_key=role.secret_key.get_secret_value(),
            )
        else:
            sts_client = boto3.client("sts", region_name=role.region)

        try:
            resp = sts_client.assume_role(
                RoleArn=role.role_arn, RoleSessionName=self.aws_settings.session_name
            )
            return resp.get("Credentials", {})
        except Exception as e:
            log.error("Error assuming role", error=str(e))
            raise

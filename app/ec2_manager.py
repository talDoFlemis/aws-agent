from pydantic import BaseModel, Field
from typing import Optional, List
from abc import ABC, abstractmethod
from mypy_boto3_ec2 import EC2Client
from mypy_boto3_ec2.type_defs import InstanceTypeDef, FilterTypeDef
from boto3.session import Session
import structlog

log = structlog.get_logger()

class GetEC2InstanceRequest(BaseModel):
    instances_type: Optional[List[str]] = Field(default=None, description="Type of EC2 instances to filter by, e.g., 't1.*' for all t1 instances.")


class IEC2Manager(ABC):
    @abstractmethod
    async def get_instances(self, request: GetEC2InstanceRequest) -> List[InstanceTypeDef]:
        pass

class Boto3EC2Manager(IEC2Manager, Session):
    def __init__(self, session: Session):
        client: EC2Client = session.client("ec2")

        self.ec2_client = client

    async def get_instances(self, request: GetEC2InstanceRequest) -> List[InstanceTypeDef]:
        filters: List[FilterTypeDef] = []

        if request.instances_type:
            log.debug("Filtering EC2 instances by type", instance_type=request.instances_type)
            filters.append({"Name": "instance-type", "Values": request.instances_type})

        log.debug("Describing EC2 instances", filters=filters)
        resp = self.ec2_client.describe_instances(Filters=filters)

        reservations = resp.get("Reservations", [])
        instances: list[InstanceTypeDef] = []

        for reservation in reservations:
            instances.extend(reservation.get("Instances", []))

        log.debug("Found EC2 instances", count=len(instances))

        return instances


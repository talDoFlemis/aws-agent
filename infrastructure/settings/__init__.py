import os
from typing import Optional, List
from ipaddress import IPv4Address
from pydantic import BaseModel, SecretStr, IPvAnyAddress, Field, field_validator
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
    PydanticBaseSettingsSource,
    YamlConfigSettingsSource,
)


class DatabaseSettings(BaseModel):
    host: str = Field(default="localhost", description="Database host")
    port: int = Field(default=5432, description="Database port")
    user: str = Field(default="postgres", description="Database user")
    password: SecretStr = Field(default=SecretStr(""), description="Database password")
    database: str = Field(default="ec2_collector", description="Database name")
    ssl: bool = Field(default=False, description="Enable SSL")
    ssl_verify: bool = Field(default=False, description="Verify SSL certificates")
    driver: str = Field(default="postgresql+psycopg2", description="Database driver")
    pool_size: int = Field(default=10, description="Connection pool size")


class HttpSettings(BaseModel):
    host: IPvAnyAddress = Field(
        default=IPv4Address("0.0.0.0"), description="HTTP server host"
    )
    port: int = Field(default=8000, description="HTTP server port")
    debug: bool = Field(default=False, description="Enable debug mode")
    prefix: str = Field(default="/", description="API prefix")
    cors_origins: List[str] = Field(
        default_factory=lambda: ["http://*", "https://*"], description="CORS origins"
    )
    reload: bool = Field(default=True, description="Enable auto-reload")
    log_level: str = Field(default="warning", description="Log level")


class TargetRoleSettings(BaseModel):
    role_arn: str = Field(..., description="AWS role ARN")
    region: str = Field(..., description="AWS region")
    refresh_time: int = Field(default=15, description="Role refresh time in minutes")
    account_id: str = Field(default="", description="AWS account ID")
    access_key: SecretStr = Field(default=SecretStr(""), description="AWS access key")
    secret_key: SecretStr = Field(default=SecretStr(""), description="AWS secret key")


class AWSSettings(BaseModel):
    target_roles: List[TargetRoleSettings] = Field(
        default_factory=list, description="List of target roles"
    )
    session_name: str = Field(default="awsagent", description="AWS session name")
    expiration_threshold_in_seconds: int = Field(
        default=10,
        description="Expiration threshold in seconds for STS assume operations",
    )
    always_refresh_sts: bool = Field(
        default=False, description="Always refresh STS credentials"
    )

    @field_validator("target_roles")
    @classmethod
    def validate_target_roles(cls, v):
        if not v or len(v) == 0:
            raise ValueError("At least one target role must be specified")
        return v


class CLISettings(BaseModel):
    ec2_filter: list[str] = Field(
        default_factory=list,
        description="EC2 instance types to filter, e.g., ['t1.*'] for all t1 instances.",
    )


class LoggingSettings(BaseModel):
    level: str = Field(default="INFO", description="Logging level")
    format: str = Field(default="json", description="Logging format (json or text)")
    file_path: Optional[str] = Field(default=None, description="Log file path")
    include_stack_trace: bool = Field(
        default=False, description="Include stack trace in logs"
    )


def create_settings(enable_cli: Optional[bool] = None) -> "Settings":
    """Create a Settings instance with optional CLI argument parsing.

    Args:
        enable_cli: Whether to enable CLI argument parsing. If None, uses
                   AWSAGENT_ENABLE_CLI environment variable (defaults to True).
    """
    if enable_cli is None:
        enable_cli = os.environ.get("AWSAGENT_ENABLE_CLI", "true").lower() == "true"

    if enable_cli:
        # Create settings with CLI parsing enabled by dynamically updating the config
        config_dict = Settings.model_config.copy()
        config_dict["cli_parse_args"] = True

        class SettingsWithCli(Settings):
            model_config = config_dict

        return SettingsWithCli()
    else:
        return Settings()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AWSAGENT_",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="ignore",
        yaml_file=["infrastructure/settings/settings.yaml", "settings.yaml"],
    )

    # Core settings
    environment: str = Field(
        default="development", description="Application environment"
    )

    # Component settings
    database: DatabaseSettings = Field(default_factory=lambda: DatabaseSettings())
    http: HttpSettings = Field(default_factory=lambda: HttpSettings())
    aws: AWSSettings = Field(default_factory=lambda: AWSSettings())
    logging: LoggingSettings = Field(default_factory=lambda: LoggingSettings())
    cli: CLISettings = Field(default_factory=lambda: CLISettings())

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, v):
        valid_envs = ["development", "staging", "production", "test"]
        if v not in valid_envs:
            raise ValueError(f"Environment must be one of: {valid_envs}")
        return v

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (
            init_settings,
            env_settings,
            YamlConfigSettingsSource(settings_cls),
        )


# Create global settings instance with CLI parsing disabled by default in test environments
# Set AWSAGENT_ENABLE_CLI=true to enable CLI parsing when needed
global_settings = create_settings(enable_cli=False)

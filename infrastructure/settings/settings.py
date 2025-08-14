from typing import Optional, List
from ipaddress import IPv4Address
from pydantic import BaseModel, SecretStr, IPvAnyAddress, Field, field_validator
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
    PydanticBaseSettingsSource,
    YamlConfigSettingsSource,
    CliSettingsSource,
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


class AWSSettings(BaseModel):
    region: str = Field(default="us-east-1", description="AWS region")
    access_key_id: Optional[str] = Field(default=None, description="AWS access key ID")
    secret_access_key: Optional[SecretStr] = Field(
        default=None, description="AWS secret access key"
    )
    session_token: Optional[SecretStr] = Field(
        default=None, description="AWS session token"
    )
    profile: Optional[str] = Field(default=None, description="AWS profile name")


class LoggingSettings(BaseModel):
    level: str = Field(default="INFO", description="Logging level")
    format: str = Field(default="json", description="Logging format (json or text)")
    file_path: Optional[str] = Field(default=None, description="Log file path")
    include_stack_trace: bool = Field(default=False, description="Include stack trace in logs")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AWSAGENT_",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="ignore",
        yaml_file=["infrastructure/settings/settings.yaml", "settings.yaml"],
        cli_parse_args=True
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
        # Priority order (highest to lowest):
        # 1. init_settings (direct initialization parameters)
        # 2. CliSettingsSource (command line arguments)
        # 3. env_settings (environment variables)
        # 4. YamlConfigSettingsSource (YAML files)
        return init_settings, CliSettingsSource(settings_cls, cli_parse_args=True), env_settings, YamlConfigSettingsSource(settings_cls)

global_settings = Settings()
"""
Comprehensive test suite for the settings module.

Tests validation, loading from environment variables, CLI arguments, 
YAML files, and priority ordering of configuration sources.
"""
import os
import tempfile
import yaml
from pathlib import Path
from unittest.mock import patch

import pytest
from pydantic import ValidationError, SecretStr

from infrastructure.settings import (
    Settings,
    DatabaseSettings,
    HttpSettings,
    AWSSettings,
    TargetRoleSettings,
    LoggingSettings,
    create_settings,
)


# Fixtures
@pytest.fixture
def clean_environment():
    """Fixture that provides a clean environment for testing."""
    # Store original environment variables that might affect settings
    env_backup = {}
    prefix = "AWSAGENT_"
    
    for key in os.environ:
        if key.startswith(prefix):
            env_backup[key] = os.environ[key]
    
    # Remove all AWSAGENT_ environment variables
    for key in list(os.environ.keys()):
        if key.startswith(prefix):
            del os.environ[key]
    
    yield
    
    # Restore original environment
    for key in list(os.environ.keys()):
        if key.startswith(prefix):
            del os.environ[key]
    
    for key, value in env_backup.items():
        os.environ[key] = value


@pytest.fixture
def enable_cli():
    """Fixture that enables CLI argument parsing for tests that need it."""
    with patch.dict(os.environ, {"AWSAGENT_ENABLE_CLI": "true"}, clear=False):
        yield


@pytest.fixture
def sample_yaml_config():
    """Fixture providing a sample YAML configuration."""
    return {
        "environment": "test",
        "database": {
            "host": "test-db.example.com",
            "port": 5433,
            "user": "test_user",
            "password": "test_password",
            "database": "test_db",
            "ssl": True,
        },
        "http": {
            "host": "127.0.0.1",
            "port": 9090,
            "debug": True,
            "prefix": "/api/test",
        },
        "aws": {
            "target_roles": [
                {
                    "role_arn": "arn:aws:iam::123456789012:role/test-role",
                    "region": "us-west-2",
                    "refresh_time": 30
                }
            ],
            "session_name": "test-profile",
            "expiration_threshold_in_seconds": 45,
            "always_refresh_sts": True
        },
        "logging": {
            "level": "DEBUG",
            "format": "text",
            "file_path": "/tmp/test.log",
        },
    }


@pytest.fixture
def sample_env_vars():
    """Fixture providing sample environment variables."""
    return {
        "AWSAGENT_ENVIRONMENT": "production",
        "AWSAGENT_DATABASE__HOST": "prod-db.example.com",
        "AWSAGENT_DATABASE__PORT": "5432",
        "AWSAGENT_DATABASE__USER": "prod_user",
        "AWSAGENT_DATABASE__PASSWORD": "prod_password",
        "AWSAGENT_DATABASE__DATABASE": "prod_db",
        "AWSAGENT_HTTP__HOST": "0.0.0.0",
        "AWSAGENT_HTTP__PORT": "8080",
        "AWSAGENT_HTTP__DEBUG": "false",
        "AWSAGENT_AWS__TARGET_ROLES": '[{"role_arn": "arn:aws:iam::123456789012:role/prod-role", "region": "eu-west-1", "refresh_time": 20}]',
        "AWSAGENT_AWS__SESSION_NAME": "prod-session",
        "AWSAGENT_AWS__EXPIRATION_THRESHOLD_IN_SECONDS": "30",
        "AWSAGENT_AWS__ALWAYS_REFRESH_STS": "true",
        "AWSAGENT_LOGGING__LEVEL": "INFO",
        "AWSAGENT_LOGGING__FORMAT": "json",
    }


# Model validation tests
class TestDatabaseSettings:
    """Test DatabaseSettings model validation and defaults."""

    def test_default_values(self):
        """Test that DatabaseSettings has correct default values."""
        db_settings = DatabaseSettings()
        
        assert db_settings.host == "localhost"
        assert db_settings.port == 5432
        assert db_settings.user == "postgres"
        assert db_settings.password.get_secret_value() == ""
        assert db_settings.database == "ec2_collector"
        assert db_settings.ssl is False
        assert db_settings.ssl_verify is False
        assert db_settings.driver == "postgresql+psycopg2"

    def test_custom_values(self):
        """Test DatabaseSettings with custom values."""
        db_settings = DatabaseSettings(
            host="custom-host",
            port=3306,
            user="testuser",
            password=SecretStr("secret123"),
            database="testdb",
            ssl=True,
            ssl_verify=True,
            driver="postgresql+asyncpg"
        )
        
        assert db_settings.host == "custom-host"
        assert db_settings.port == 3306
        assert db_settings.user == "testuser"
        assert db_settings.password.get_secret_value() == "secret123"
        assert db_settings.database == "testdb"
        assert db_settings.ssl is True
        assert db_settings.ssl_verify is True
        assert db_settings.driver == "postgresql+asyncpg"


class TestHttpSettings:
    """Test HttpSettings model validation and defaults."""

    def test_default_values(self):
        """Test that HttpSettings has correct default values."""
        http_settings = HttpSettings()
        
        assert str(http_settings.host) == "0.0.0.0"
        assert http_settings.port == 8000
        assert http_settings.debug is False
        assert http_settings.prefix == "/"
        assert http_settings.cors_origins == ["http://*", "https://*"]
        assert http_settings.reload is True
        assert http_settings.log_level == "warning"

    def test_custom_values(self):
        """Test HttpSettings with custom values."""
        # Test with string that will be converted to IP
        http_settings = HttpSettings(
            port=3000,
            debug=True,
            prefix="/api/v1",
            cors_origins=["http://localhost:3000"],
            reload=False,
            log_level="debug"
        )
        
        assert http_settings.port == 3000
        assert http_settings.debug is True
        assert http_settings.prefix == "/api/v1"
        assert http_settings.cors_origins == ["http://localhost:3000"]
        assert http_settings.reload is False
        assert http_settings.log_level == "debug"


class TestAWSSettings:
    """Test AWSSettings model validation and defaults."""

    def test_default_values(self):
        """Test that AWSSettings has correct default values."""
        target_role = TargetRoleSettings(
            role_arn="arn:aws:iam::123456789012:role/test-role",
            region="us-east-1"
        )
        
        aws_settings = AWSSettings(target_roles=[target_role])
        
        assert aws_settings.session_name == "awsagent"
        assert aws_settings.expiration_threshold_in_seconds == 10
        assert aws_settings.always_refresh_sts is False
        assert len(aws_settings.target_roles) == 1

    def test_expiration_threshold_custom_value(self):
        """Test AWSSettings with custom expiration_threshold_in_seconds."""
        target_role = TargetRoleSettings(
            role_arn="arn:aws:iam::123456789012:role/test-role",
            region="us-east-1"
        )
        
        aws_settings = AWSSettings(
            target_roles=[target_role],
            expiration_threshold_in_seconds=30
        )
        
        assert aws_settings.expiration_threshold_in_seconds == 30
        assert aws_settings.always_refresh_sts is False  # default
        assert aws_settings.session_name == "awsagent"  # default

    def test_always_refresh_sts_custom_value(self):
        """Test AWSSettings with custom always_refresh_sts."""
        target_role = TargetRoleSettings(
            role_arn="arn:aws:iam::123456789012:role/test-role",
            region="us-east-1"
        )
        
        aws_settings = AWSSettings(
            target_roles=[target_role],
            always_refresh_sts=True
        )
        
        assert aws_settings.always_refresh_sts is True
        assert aws_settings.expiration_threshold_in_seconds == 10  # default
        assert aws_settings.session_name == "awsagent"  # default

    def test_all_aws_properties_custom_values(self):
        """Test AWSSettings with all custom properties."""
        target_role = TargetRoleSettings(
            role_arn="arn:aws:iam::123456789012:role/test-role",
            region="us-west-2",
            refresh_time=30
        )
        
        aws_settings = AWSSettings(
            target_roles=[target_role],
            session_name="custom-session",
            expiration_threshold_in_seconds=60,
            always_refresh_sts=True
        )
        
        assert aws_settings.session_name == "custom-session"
        assert aws_settings.expiration_threshold_in_seconds == 60
        assert aws_settings.always_refresh_sts is True
        assert len(aws_settings.target_roles) == 1
        assert aws_settings.target_roles[0].refresh_time == 30

    def test_expiration_threshold_validation(self):
        """Test that expiration_threshold_in_seconds accepts valid values."""
        target_role = TargetRoleSettings(
            role_arn="arn:aws:iam::123456789012:role/test-role",
            region="us-east-1"
        )
        
        # Test minimum value
        aws_settings1 = AWSSettings(
            target_roles=[target_role],
            expiration_threshold_in_seconds=1
        )
        assert aws_settings1.expiration_threshold_in_seconds == 1
        
        # Test larger value
        aws_settings2 = AWSSettings(
            target_roles=[target_role],
            expiration_threshold_in_seconds=3600  # 1 hour
        )
        assert aws_settings2.expiration_threshold_in_seconds == 3600

    def test_custom_values_with_target_roles(self):
        """Test AWSSettings with custom values and target roles."""
        target_role = TargetRoleSettings(
            role_arn="arn:aws:iam::123456789012:role/test-role",
            region="us-west-2",
            refresh_time=30
        )
        
        aws_settings = AWSSettings(
            target_roles=[target_role],
            session_name="test-session"
        )
        
        assert len(aws_settings.target_roles) == 1
        assert aws_settings.target_roles[0].role_arn == "arn:aws:iam::123456789012:role/test-role"
        assert aws_settings.target_roles[0].region == "us-west-2"
        assert aws_settings.target_roles[0].refresh_time == 30
        assert aws_settings.session_name == "test-session"

    def test_target_roles_validation_empty_list(self):
        """Test that validation fails when target_roles is empty."""
        with pytest.raises(ValidationError) as exc_info:
            AWSSettings(target_roles=[])
        
        assert "At least one target role must be specified" in str(exc_info.value)

    def test_target_roles_validation_works(self):
        """Test that target roles validation works correctly."""
        # Test that explicitly setting empty list raises validation error
        with pytest.raises(ValidationError) as exc_info:
            AWSSettings(target_roles=[])
        
        assert "At least one target role must be specified" in str(exc_info.value)
        
        # Test that setting valid target role works
        target_role = TargetRoleSettings(
            role_arn="arn:aws:iam::123456789012:role/test-role",
            region="us-east-1",
            refresh_time=25
        )
        
        aws_settings = AWSSettings(target_roles=[target_role])
        assert len(aws_settings.target_roles) == 1

    def test_multiple_target_roles(self):
        """Test AWSSettings with multiple target roles."""
        target_role1 = TargetRoleSettings(
            role_arn="arn:aws:iam::123456789012:role/test-role-1",
            region="us-east-1",
            refresh_time=10
        )
        target_role2 = TargetRoleSettings(
            role_arn="arn:aws:iam::123456789013:role/test-role-2",
            region="us-west-2",
            refresh_time=20
        )
        
        aws_settings = AWSSettings(
            target_roles=[target_role1, target_role2],
            session_name="multi-role-session"
        )
        
        assert len(aws_settings.target_roles) == 2
        assert aws_settings.target_roles[0].role_arn == "arn:aws:iam::123456789012:role/test-role-1"
        assert aws_settings.target_roles[0].refresh_time == 10
        assert aws_settings.target_roles[1].role_arn == "arn:aws:iam::123456789013:role/test-role-2"
        assert aws_settings.target_roles[1].refresh_time == 20
        assert aws_settings.session_name == "multi-role-session"


class TestTargetRoleSettings:
    """Test TargetRoleSettings model validation and defaults."""

    def test_default_refresh_time(self):
        """Test that TargetRoleSettings has correct default refresh_time."""
        target_role = TargetRoleSettings(
            role_arn="arn:aws:iam::123456789012:role/test-role",
            region="us-east-1"
        )
        
        assert target_role.refresh_time == 15  # default value
        assert target_role.role_arn == "arn:aws:iam::123456789012:role/test-role"
        assert target_role.region == "us-east-1"

    def test_custom_refresh_time(self):
        """Test TargetRoleSettings with custom refresh_time."""
        target_role = TargetRoleSettings(
            role_arn="arn:aws:iam::123456789012:role/test-role",
            region="us-west-2",
            refresh_time=45
        )
        
        assert target_role.refresh_time == 45
        assert target_role.role_arn == "arn:aws:iam::123456789012:role/test-role"
        assert target_role.region == "us-west-2"

    def test_refresh_time_validation(self):
        """Test that refresh_time accepts valid values."""
        # Test minimum reasonable value
        target_role1 = TargetRoleSettings(
            role_arn="arn:aws:iam::123456789012:role/test-role",
            region="us-east-1",
            refresh_time=1
        )
        assert target_role1.refresh_time == 1
        
        # Test maximum reasonable value
        target_role2 = TargetRoleSettings(
            role_arn="arn:aws:iam::123456789012:role/test-role",
            region="us-east-1",
            refresh_time=1440  # 24 hours
        )
        assert target_role2.refresh_time == 1440


class TestLoggingSettings:
    """Test LoggingSettings model validation and defaults."""

    def test_default_values(self):
        """Test that LoggingSettings has correct default values."""
        logging_settings = LoggingSettings()
        
        assert logging_settings.level == "INFO"
        assert logging_settings.format == "json"
        assert logging_settings.file_path is None

    def test_custom_values(self):
        """Test LoggingSettings with custom values."""
        logging_settings = LoggingSettings(
            level="DEBUG",
            format="text",
            file_path="/var/log/app.log"
        )
        
        assert logging_settings.level == "DEBUG"
        assert logging_settings.format == "text"
        assert logging_settings.file_path == "/var/log/app.log"


class TestSettingsEnvironmentValidation:
    """Test Settings environment field validation."""

    def test_valid_environments(self):
        """Test that valid environment values are accepted."""
        valid_envs = ["development", "staging", "production", "test"]
        
        for env in valid_envs:
            with patch("sys.argv", ["test"]):
                settings = Settings(environment=env)
                assert settings.environment == env

    def test_invalid_environment(self):
        """Test that invalid environment values raise ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            with patch("sys.argv", ["test"]):
                Settings(environment="invalid")
        
        assert "Environment must be one of" in str(exc_info.value)

    def test_default_environment(self):
        """Test that default environment is 'development'."""
        with patch("sys.argv", ["test"]):
            settings = Settings()
            assert settings.environment == "development"


class TestSettingsDefaults:
    """Test Settings class default values and structure."""

    def test_default_settings(self):
        """Test that Settings initializes with correct defaults."""
        with patch("sys.argv", ["test"]):
            settings = Settings()
            
            assert settings.environment == "development"
            assert isinstance(settings.database, DatabaseSettings)
            assert isinstance(settings.http, HttpSettings)
            assert isinstance(settings.aws, AWSSettings)
            assert isinstance(settings.logging, LoggingSettings)


# Environment variable loading tests
class TestSettingsFromEnvironmentVariables:
    """Test loading settings from environment variables."""

    def test_environment_variable_loading(self, clean_environment):
        """Test that environment variables are loaded correctly."""
        env_vars = {
            "AWSAGENT_ENVIRONMENT": "production",
            "AWSAGENT_DATABASE__HOST": "prod-db.example.com",
            "AWSAGENT_DATABASE__PORT": "5433",
            "AWSAGENT_DATABASE__USER": "prod_user",
            "AWSAGENT_DATABASE__PASSWORD": "secret_password",
            "AWSAGENT_DATABASE__DATABASE": "prod_db",
            "AWSAGENT_HTTP__PORT": "9000",
            "AWSAGENT_HTTP__DEBUG": "true",
            "AWSAGENT_AWS__TARGET_ROLES": '[{"role_arn": "arn:aws:iam::123456789012:role/test-role", "region": "eu-west-1", "refresh_time": 25}]',
            "AWSAGENT_AWS__SESSION_NAME": "test-session",
            "AWSAGENT_LOGGING__LEVEL": "DEBUG",
            "AWSAGENT_LOGGING__FORMAT": "text",
        }
        
        with patch.dict(os.environ, env_vars, clear=False):
            with patch("sys.argv", ["test"]):
                settings = Settings()
                
                assert settings.environment == "production"
                assert settings.database.host == "prod-db.example.com"
                assert settings.database.port == 5433
                assert settings.database.user == "prod_user"
                assert settings.database.password.get_secret_value() == "secret_password"
                assert settings.database.database == "prod_db"
                assert settings.http.port == 9000
                assert settings.http.debug is True
                assert len(settings.aws.target_roles) == 1
                assert settings.aws.target_roles[0].role_arn == "arn:aws:iam::123456789012:role/test-role"
                assert settings.aws.target_roles[0].region == "eu-west-1"
                assert settings.aws.target_roles[0].refresh_time == 25
                assert settings.aws.session_name == "test-session"
                assert settings.logging.level == "DEBUG"
                assert settings.logging.format == "text"

    def test_partial_environment_override(self, clean_environment):
        """Test that environment variables override defaults partially."""
        env_vars = {
            "AWSAGENT_DATABASE__HOST": "custom-host",
            "AWSAGENT_HTTP__PORT": "3000",
        }
        
        with patch.dict(os.environ, env_vars, clear=False):
            with patch("sys.argv", ["test"]):
                settings = Settings()
                
                # Overridden values
                assert settings.database.host == "custom-host"
                assert settings.http.port == 3000
                
                # Values from YAML config should remain (since env doesn't override them)
                assert settings.database.port == 3306  # from YAML
                assert settings.database.user == "awsagent"  # from YAML
                assert str(settings.http.host) == "0.0.0.0"  # default

    def test_environment_nested_delimiter(self, clean_environment):
        """Test that nested environment variables work with double underscore delimiter."""
        env_vars = {
            "AWSAGENT_DATABASE__SSL": "true",
            "AWSAGENT_DATABASE__SSL_VERIFY": "true",
        }
        
        with patch.dict(os.environ, env_vars, clear=False):
            with patch("sys.argv", ["test"]):
                settings = Settings()
                
                assert settings.database.ssl is True
                assert settings.database.ssl_verify is True

    def test_case_insensitive_environment_variables(self, clean_environment):
        """Test that environment variable names are case insensitive."""
        env_vars = {
            "awsagent_environment": "test",  # lowercase
            "AWSAGENT_DATABASE__HOST": "test-host",  # uppercase
        }
        
        with patch.dict(os.environ, env_vars, clear=False):
            with patch("sys.argv", ["test"]):
                settings = Settings()
                
                assert settings.environment == "test"
                assert settings.database.host == "test-host"

    def test_target_role_refresh_time_from_environment(self, clean_environment):
        """Test that target role refresh_time can be set via environment variables."""
        env_vars = {
            "AWSAGENT_AWS__TARGET_ROLES": '[{"role_arn": "arn:aws:iam::123456789012:role/test-role", "region": "us-east-1", "refresh_time": 60}]',
        }
        
        with patch.dict(os.environ, env_vars, clear=False):
            with patch("sys.argv", ["test"]):
                settings = Settings()
                
                assert len(settings.aws.target_roles) == 1
                assert settings.aws.target_roles[0].refresh_time == 60
                assert settings.aws.target_roles[0].role_arn == "arn:aws:iam::123456789012:role/test-role"
                assert settings.aws.target_roles[0].region == "us-east-1"

    def test_multiple_target_roles_different_refresh_times_from_environment(self, clean_environment):
        """Test multiple target roles with different refresh times via environment variables."""
        env_vars = {
            "AWSAGENT_AWS__TARGET_ROLES": '[{"role_arn": "arn:aws:iam::123456789012:role/role1", "region": "us-east-1", "refresh_time": 10}, {"role_arn": "arn:aws:iam::123456789013:role/role2", "region": "us-west-2", "refresh_time": 30}]',
        }
        
        with patch.dict(os.environ, env_vars, clear=False):
            with patch("sys.argv", ["test"]):
                settings = Settings()
                
                assert len(settings.aws.target_roles) == 2
                assert settings.aws.target_roles[0].refresh_time == 10
                assert settings.aws.target_roles[0].region == "us-east-1"
                assert settings.aws.target_roles[1].refresh_time == 30
                assert settings.aws.target_roles[1].region == "us-west-2"

    def test_aws_expiration_threshold_from_environment(self, clean_environment):
        """Test that AWS expiration_threshold_in_seconds can be set via environment variables."""
        env_vars = {
            "AWSAGENT_AWS__TARGET_ROLES": '[{"role_arn": "arn:aws:iam::123456789012:role/test-role", "region": "us-east-1"}]',
            "AWSAGENT_AWS__EXPIRATION_THRESHOLD_IN_SECONDS": "120",
        }
        
        with patch.dict(os.environ, env_vars, clear=False):
            with patch("sys.argv", ["test"]):
                settings = Settings()
                
                assert settings.aws.expiration_threshold_in_seconds == 120
                assert settings.aws.always_refresh_sts is False  # default value

    def test_aws_always_refresh_sts_from_environment(self, clean_environment):
        """Test that AWS always_refresh_sts can be set via environment variables."""
        env_vars = {
            "AWSAGENT_AWS__TARGET_ROLES": '[{"role_arn": "arn:aws:iam::123456789012:role/test-role", "region": "us-east-1"}]',
            "AWSAGENT_AWS__ALWAYS_REFRESH_STS": "true",
        }
        
        with patch.dict(os.environ, env_vars, clear=False):
            with patch("sys.argv", ["test"]):
                settings = Settings()
                
                assert settings.aws.always_refresh_sts is True
                assert settings.aws.expiration_threshold_in_seconds == 10  # default value

    def test_aws_all_new_properties_from_environment(self, clean_environment):
        """Test that all new AWS properties can be set via environment variables."""
        env_vars = {
            "AWSAGENT_AWS__TARGET_ROLES": '[{"role_arn": "arn:aws:iam::123456789012:role/test-role", "region": "us-east-1"}]',
            "AWSAGENT_AWS__SESSION_NAME": "custom-session",
            "AWSAGENT_AWS__EXPIRATION_THRESHOLD_IN_SECONDS": "300",
            "AWSAGENT_AWS__ALWAYS_REFRESH_STS": "true",
        }
        
        with patch.dict(os.environ, env_vars, clear=False):
            with patch("sys.argv", ["test"]):
                settings = Settings()
                
                assert settings.aws.session_name == "custom-session"
                assert settings.aws.expiration_threshold_in_seconds == 300
                assert settings.aws.always_refresh_sts is True
                assert len(settings.aws.target_roles) == 1

    def test_aws_boolean_string_variations_from_environment(self, clean_environment):
        """Test that AWS boolean properties accept various string representations."""
        # Test different string representations of boolean values
        test_cases = [
            ("true", True),
            ("True", True),
            ("TRUE", True),
            ("1", True),
            ("false", False),
            ("False", False),
            ("FALSE", False),
            ("0", False),
        ]
        
        for bool_str, expected_value in test_cases:
            env_vars = {
                "AWSAGENT_AWS__TARGET_ROLES": '[{"role_arn": "arn:aws:iam::123456789012:role/test-role", "region": "us-east-1"}]',
                "AWSAGENT_AWS__ALWAYS_REFRESH_STS": bool_str,
            }
            
            with patch.dict(os.environ, env_vars, clear=False):
                with patch("sys.argv", ["test"]):
                    settings = Settings()
                    
                    assert settings.aws.always_refresh_sts is expected_value, f"Failed for bool_str: {bool_str}"


# YAML file loading tests
class TestSettingsFromYamlFile:
    """Test loading settings from YAML configuration files."""

    def test_yaml_file_loading(self, sample_yaml_config, clean_environment):
        """Test that YAML configuration file is loaded correctly."""
        with tempfile.TemporaryDirectory() as temp_dir:
            settings_file = Path(temp_dir) / "settings.yaml"
            with open(settings_file, 'w') as f:
                yaml.dump(sample_yaml_config, f)
            
            # Change to the temp directory so settings.yaml is found
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                with patch("sys.argv", ["test"]):
                    settings = Settings()
                    
                    assert settings.environment == "test"
                    assert settings.database.host == "test-db.example.com"
                    assert settings.database.port == 5433
                    assert settings.database.user == "test_user"
                    assert settings.database.password.get_secret_value() == "test_password"
                    assert settings.database.database == "test_db"
                    assert settings.http.port == 9090
                    assert settings.http.debug is True
                    assert settings.http.prefix == "/api/test"
                    assert len(settings.aws.target_roles) == 1
                    assert settings.aws.target_roles[0].role_arn == "arn:aws:iam::123456789012:role/test-role"
                    assert settings.aws.target_roles[0].region == "us-west-2"
                    assert settings.aws.target_roles[0].refresh_time == 30
                    assert settings.aws.session_name == "test-profile"
                    assert settings.aws.expiration_threshold_in_seconds == 45
                    assert settings.aws.always_refresh_sts is True
                    assert settings.logging.level == "DEBUG"
                    assert settings.logging.format == "text"
                    assert settings.logging.file_path == "/tmp/test.log"
            finally:
                os.chdir(original_cwd)

    def test_partial_yaml_configuration(self, clean_environment):
        """Test that YAML file provides partial configuration."""
        yaml_content = {
            "database": {
                "host": "yaml-host",
                "port": 3306,
            },
            "logging": {
                "level": "ERROR",
            },
        }
        
        with tempfile.TemporaryDirectory() as temp_dir:
            settings_file = Path(temp_dir) / "settings.yaml"
            with open(settings_file, 'w') as f:
                yaml.dump(yaml_content, f)
            
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                with patch("sys.argv", ["test"]):
                    settings = Settings()
                    
                    # Values from YAML
                    assert settings.database.host == "yaml-host"
                    assert settings.database.port == 3306
                    assert settings.logging.level == "ERROR"
                    
                    # Default values should remain for non-specified fields
                    assert settings.environment == "development"  # default
                    assert settings.database.user == "postgres"  # default
                    assert settings.http.port == 8000  # default
            finally:
                os.chdir(original_cwd)

    def test_missing_yaml_file(self, clean_environment):
        """Test behavior when YAML file doesn't exist."""
        with tempfile.TemporaryDirectory() as temp_dir:
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)  # Directory with no settings.yaml
                with patch("sys.argv", ["test"]):
                    settings = Settings()
                    
                    assert settings.environment == "development"
                    assert settings.database.host == "localhost"
                    assert settings.http.port == 8000
            finally:
                os.chdir(original_cwd)

    def test_yaml_target_role_refresh_time(self, clean_environment):
        """Test that target role refresh_time can be set via YAML configuration."""
        yaml_content = {
            "aws": {
                "target_roles": [
                    {
                        "role_arn": "arn:aws:iam::123456789012:role/yaml-test-role",
                        "region": "us-west-1",
                        "refresh_time": 75
                    }
                ],
                "session_name": "yaml-test-session"
            }
        }
        
        with tempfile.TemporaryDirectory() as temp_dir:
            settings_file = Path(temp_dir) / "settings.yaml"
            with open(settings_file, 'w') as f:
                yaml.dump(yaml_content, f)
            
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                with patch("sys.argv", ["test"]):
                    settings = Settings()
                    
                    assert len(settings.aws.target_roles) == 1
                    assert settings.aws.target_roles[0].refresh_time == 75
                    assert settings.aws.target_roles[0].role_arn == "arn:aws:iam::123456789012:role/yaml-test-role"
                    assert settings.aws.target_roles[0].region == "us-west-1"
                    assert settings.aws.session_name == "yaml-test-session"
            finally:
                os.chdir(original_cwd)

    def test_yaml_aws_new_properties(self, clean_environment):
        """Test that new AWS properties can be set via YAML configuration."""
        yaml_content = {
            "aws": {
                "target_roles": [
                    {
                        "role_arn": "arn:aws:iam::123456789012:role/yaml-test-role",
                        "region": "eu-central-1",
                        "refresh_time": 25
                    }
                ],
                "session_name": "yaml-session",
                "expiration_threshold_in_seconds": 90,
                "always_refresh_sts": True
            }
        }
        
        with tempfile.TemporaryDirectory() as temp_dir:
            settings_file = Path(temp_dir) / "settings.yaml"
            with open(settings_file, 'w') as f:
                yaml.dump(yaml_content, f)
            
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                with patch("sys.argv", ["test"]):
                    settings = Settings()
                    
                    assert settings.aws.session_name == "yaml-session"
                    assert settings.aws.expiration_threshold_in_seconds == 90
                    assert settings.aws.always_refresh_sts is True
                    assert len(settings.aws.target_roles) == 1
                    assert settings.aws.target_roles[0].role_arn == "arn:aws:iam::123456789012:role/yaml-test-role"
                    assert settings.aws.target_roles[0].region == "eu-central-1"
                    assert settings.aws.target_roles[0].refresh_time == 25
            finally:
                os.chdir(original_cwd)

    def test_yaml_aws_properties_defaults(self, clean_environment):
        """Test that AWS properties use defaults when not specified in YAML."""
        yaml_content = {
            "aws": {
                "target_roles": [
                    {
                        "role_arn": "arn:aws:iam::123456789012:role/minimal-role",
                        "region": "us-east-1"
                    }
                ]
                # Only target_roles specified, other properties should use defaults
            }
        }
        
        with tempfile.TemporaryDirectory() as temp_dir:
            settings_file = Path(temp_dir) / "settings.yaml"
            with open(settings_file, 'w') as f:
                yaml.dump(yaml_content, f)
            
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                with patch("sys.argv", ["test"]):
                    settings = Settings()
                    
                    # New properties should have default values
                    assert settings.aws.session_name == "awsagent"  # default
                    assert settings.aws.expiration_threshold_in_seconds == 10  # default
                    assert settings.aws.always_refresh_sts is False  # default
                    assert len(settings.aws.target_roles) == 1
                    assert settings.aws.target_roles[0].refresh_time == 15  # default for target role
            finally:
                os.chdir(original_cwd)


# CLI argument tests
class TestSettingsFromCliArguments:
    """Test loading settings from CLI arguments."""

    def test_cli_argument_parsing(self, clean_environment, enable_cli):
        """Test that CLI arguments are parsed correctly."""
        cli_args = [
            "test",  # program name
            "--environment", "production",
            "--database.host", "cli-host",
            "--database.port", "5435",
            "--http.port", "9090",
            "--aws.session_name", "cli-session",
            "--logging.level", "CRITICAL",
        ]
        
        with patch("sys.argv", cli_args):
            # We need to provide at least one target role via env var since CLI args 
            # for complex nested structures are complex
            with patch.dict(os.environ, {
                "AWSAGENT_AWS__TARGET_ROLES": '[{"role_arn": "arn:aws:iam::123456789012:role/cli-role", "region": "ap-southeast-1", "refresh_time": 10}]'
            }, clear=False):
                settings = create_settings(enable_cli=True)
                
                assert settings.environment == "production"
                assert settings.database.host == "cli-host"
                assert settings.database.port == 5435
                assert settings.http.port == 9090
                assert settings.aws.session_name == "cli-session"
                assert len(settings.aws.target_roles) == 1
                assert settings.aws.target_roles[0].region == "ap-southeast-1"
                assert settings.logging.level == "CRITICAL"

    def test_cli_boolean_arguments(self, clean_environment, enable_cli):
        """Test that CLI boolean arguments work correctly."""
        cli_args = [
            "test",
            "--database.ssl", "true",
            "--http.debug", "false",
        ]
        
        with patch("sys.argv", cli_args):
            # Provide target roles via env var since they're required
            with patch.dict(os.environ, {
                "AWSAGENT_AWS__TARGET_ROLES": '[{"role_arn": "arn:aws:iam::123456789012:role/test-role", "region": "us-east-1", "refresh_time": 10}]'
            }, clear=False):
                settings = create_settings(enable_cli=True)
                
                assert settings.database.ssl is True
                assert settings.http.debug is False


# Priority order tests
class TestSettingsPriorityOrder:
    """Test the priority order of different configuration sources."""

    def test_environment_overrides_yaml(self, clean_environment):
        """Test that environment variables override YAML configuration."""
        yaml_content = {
            "database": {"host": "yaml-host", "port": 3306},
            "http": {"port": 8080},
        }
        
        env_vars = {
            "AWSAGENT_DATABASE__HOST": "env-host",
            "AWSAGENT_HTTP__PORT": "9000",
        }
        
        with tempfile.TemporaryDirectory() as temp_dir:
            settings_file = Path(temp_dir) / "settings.yaml"
            with open(settings_file, 'w') as f:
                yaml.dump(yaml_content, f)
            
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                with patch.dict(os.environ, env_vars, clear=False):
                    with patch("sys.argv", ["test"]):
                        settings = Settings()
                        
                        # Environment should override YAML
                        assert settings.database.host == "env-host"
                        assert settings.http.port == 9000
                        
                        # YAML values should be used where env vars don't exist
                        assert settings.database.port == 3306
            finally:
                os.chdir(original_cwd)

    def test_cli_overrides_all(self, clean_environment, enable_cli):
        """Test that CLI arguments override both environment and YAML."""
        yaml_content = {
            "database": {"host": "yaml-host"},
            "http": {"port": 8080},
        }
        
        env_vars = {
            "AWSAGENT_DATABASE__HOST": "env-host",
            "AWSAGENT_HTTP__PORT": "9000",
        }
        
        cli_args = [
            "test",
            "--database.host", "cli-host",
            "--http.port", "7000",
        ]
        
        with tempfile.TemporaryDirectory() as temp_dir:
            settings_file = Path(temp_dir) / "settings.yaml"
            with open(settings_file, 'w') as f:
                yaml.dump(yaml_content, f)
            
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                with patch.dict(os.environ, env_vars, clear=False):
                    with patch("sys.argv", cli_args):
                        settings = create_settings(enable_cli=True)
                        
                        # CLI should override everything
                        assert settings.database.host == "cli-host"
                        assert settings.http.port == 7000
            finally:
                os.chdir(original_cwd)


# Validation and error handling tests
class TestSettingsValidation:
    """Test settings validation and error handling."""

    def test_invalid_environment_from_env_var(self, clean_environment):
        """Test that invalid environment values from env vars raise ValidationError."""
        env_vars = {
            "AWSAGENT_ENVIRONMENT": "invalid_env",
        }
        
        with patch.dict(os.environ, env_vars, clear=False):
            with patch("sys.argv", ["test"]):
                with pytest.raises(ValueError) as exc_info:
                    Settings()
                
                assert "Environment must be one of" in str(exc_info.value)

    def test_invalid_port_from_env_var(self, clean_environment):
        """Test that invalid port values from env vars raise ValidationError."""
        env_vars = {
            "AWSAGENT_HTTP__PORT": "invalid_port",
        }
        
        with patch.dict(os.environ, env_vars, clear=False):
            with patch("sys.argv", ["test"]):
                with pytest.raises(ValueError):
                    Settings()

    def test_invalid_yaml_structure(self, clean_environment):
        """Test behavior with invalid YAML structure."""
        yaml_content = {
            "database": {
                "port": "invalid_port",  # Should be integer
            }
        }
        
        with tempfile.TemporaryDirectory() as temp_dir:
            settings_file = Path(temp_dir) / "settings.yaml"
            with open(settings_file, 'w') as f:
                yaml.dump(yaml_content, f)
            
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                with patch("sys.argv", ["test"]):
                    with pytest.raises(ValueError):
                        Settings()
            finally:
                os.chdir(original_cwd)


# Integration tests
class TestSettingsIntegration:
    """Integration tests that validate the settings module works correctly."""

    def test_environment_variables_integration(self, clean_environment):
        """Integration test that validates environment variable loading."""
        env_vars = {
            "AWSAGENT_ENVIRONMENT": "test",
            "AWSAGENT_DATABASE__HOST": "test-host",
            "AWSAGENT_DATABASE__PORT": "3306",
            "AWSAGENT_HTTP__PORT": "9000",
            "AWSAGENT_AWS__TARGET_ROLES": '[{"role_arn": "arn:aws:iam::123456789012:role/integration-role", "region": "eu-west-1", "refresh_time": 20}]',
        }
        
        with patch.dict(os.environ, env_vars, clear=False):
            with patch("sys.argv", ["test"]):
                settings = Settings()
                
                assert settings.environment == "test"
                assert settings.database.host == "test-host"
                assert settings.database.port == 3306
                assert settings.http.port == 9000
                assert len(settings.aws.target_roles) == 1
                assert settings.aws.target_roles[0].region == "eu-west-1"

    def test_yaml_file_integration(self, clean_environment):
        """Integration test that validates YAML file loading."""
        yaml_content = {
            "environment": "staging",
            "database": {
                "host": "staging-host",
                "port": 5433,
            },
            "http": {
                "port": 8080,
                "debug": True,
            },
        }
        
        with tempfile.TemporaryDirectory() as temp_dir:
            settings_file = Path(temp_dir) / "settings.yaml"
            with open(settings_file, 'w') as f:
                yaml.dump(yaml_content, f)
            
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                with patch("sys.argv", ["test"]):
                    settings = Settings()
                    
                    assert settings.environment == "staging"
                    assert settings.database.host == "staging-host"
                    assert settings.database.port == 5433
                    assert settings.http.port == 8080
                    assert settings.http.debug is True
            finally:
                os.chdir(original_cwd)

    def test_cli_arguments_integration(self, clean_environment, enable_cli):
        """Integration test that validates CLI argument parsing."""
        cli_args = [
            "test",
            "--environment", "production",
            "--database.host", "prod-host",
            "--http.port", "8081",
            "--aws.session_name", "prod-cli-session",
        ]
        
        with patch("sys.argv", cli_args):
            # Provide target roles via env var since CLI for complex structures is complex
            with patch.dict(os.environ, {
                "AWSAGENT_AWS__TARGET_ROLES": '[{"role_arn": "arn:aws:iam::123456789012:role/cli-integration-role", "region": "us-west-2", "refresh_time": 35}]'
            }, clear=False):
                settings = create_settings(enable_cli=True)
                
                assert settings.environment == "production"
                assert settings.database.host == "prod-host"
                assert settings.http.port == 8081
                assert settings.aws.session_name == "prod-cli-session"
                assert len(settings.aws.target_roles) == 1
                assert settings.aws.target_roles[0].region == "us-west-2"

    def test_complete_configuration_integration(self, clean_environment, enable_cli):
        """Integration test with all configuration sources combined."""
        # YAML provides base configuration
        yaml_content = {
            "environment": "staging",
            "database": {"host": "yaml-host", "port": 5433},
            "http": {"port": 8080},
            "aws": {
                "target_roles": [
                    {
                        "role_arn": "arn:aws:iam::123456789012:role/yaml-role",
                        "region": "us-east-1",
                        "refresh_time": 40
                    }
                ],
                "session_name": "yaml-session"
            },
        }
        
        # Environment variables override some YAML values
        env_vars = {
            "AWSAGENT_DATABASE__HOST": "env-host",
            "AWSAGENT_HTTP__PORT": "9000",
            "AWSAGENT_AWS__TARGET_ROLES": '[{"role_arn": "arn:aws:iam::123456789012:role/env-role", "region": "eu-west-1", "refresh_time": 50}]',
        }
        
        # CLI arguments override everything
        cli_args = [
            "test",
            "--database.host", "cli-host",
            "--aws.session_name", "cli-session",
        ]
        
        with tempfile.TemporaryDirectory() as temp_dir:
            settings_file = Path(temp_dir) / "settings.yaml"
            with open(settings_file, 'w') as f:
                yaml.dump(yaml_content, f)
            
            original_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                with patch.dict(os.environ, env_vars, clear=False):
                    with patch("sys.argv", cli_args):
                        settings = create_settings(enable_cli=True)
                        
                        # CLI takes highest priority
                        assert settings.database.host == "cli-host"
                        assert settings.aws.session_name == "cli-session"
                        
                        # Environment overrides YAML for target_roles
                        assert len(settings.aws.target_roles) == 1
                        assert settings.aws.target_roles[0].region == "eu-west-1"
                        
                        # Environment overrides YAML where CLI doesn't specify
                        assert settings.http.port == 9000
                        
                        # YAML values used where neither env nor CLI specify
                        assert settings.environment == "staging"
                        assert settings.database.port == 5433
            finally:
                os.chdir(original_cwd)

# EC2 Collector Agent

A Python-based AWS EC2 monitoring and collection agent that provides both a REST API and CLI interface for retrieving EC2 instance information. The application is built with FastAPI, uses async operations, and includes proper logging and database integration.

## Features

- **REST API**: FastAPI-based web service for EC2 instance management
- **CLI Interface**: Command-line tool for EC2 instance collection
- **Async Operations**: Full async/await support for better performance
- **Database Integration**: MySQL database with async SQLAlchemy
- **AWS Integration**: Boto3-based EC2 management with role assumption support
- **Structured Logging**: Comprehensive logging with structlog
- **Health Checks**: Database and application health monitoring
- **Docker Support**: Full containerization with Docker Compose
- **Configuration Management**: YAML-based configuration with environment overrides

## Technology Stack

- **Python 3.12+** - Core runtime
- **FastAPI** - Web framework
- **SQLAlchemy** - Database ORM with async support
- **Boto3** - AWS SDK integration
- **MySQL** - Database backend
- **Docker & Docker Compose** - Containerization
- **UV** - Python package management
- **Pydantic** - Data validation and settings
- **Structlog** - Structured logging
- **Pytest** - Testing framework

## Project Structure

```
ec2-collector-agent/
├── app/                    # Application core
│   ├── cli.py             # CLI interface
│   ├── database.py        # Database connections and repositories
│   ├── ec2_manager.py     # AWS EC2 management
│   ├── main.py            # FastAPI application
│   └── middlewares.py     # Custom middleware
├── domain/                # Domain layer
│   └── interfaces/        # Abstract interfaces
├── infrastructure/        # Infrastructure layer
│   ├── aws/              # AWS configurations
│   ├── database/         # Database implementations
│   ├── logging/          # Logging configuration
│   └── settings/         # Configuration management
├── tests/                # Test suite
├── web/                  # Web layer components
├── docker-compose.yaml   # Container orchestration
├── Dockerfile           # Container definition
├── pyproject.toml       # Python project configuration
└── Taskfile.yaml        # Task automation
```

## Quick Start

### Prerequisites

- Python 3.12 or higher
- [UV](https://docs.astral.sh/uv/) package manager
- Docker and Docker Compose
- AWS credentials configured

### Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd ec2-collector-agent
   ```

2. **Install dependencies**
   ```bash
   uv sync
   ```

3. **Configure AWS credentials**
   ```bash
   aws configure
   # or set environment variables:
   export AWS_ACCESS_KEY_ID=your_access_key
   export AWS_SECRET_ACCESS_KEY=your_secret_key
   export AWS_DEFAULT_REGION=us-east-1
   ```

### Running with Docker (Recommended)

1. **Start the full stack**
   ```bash
   docker compose up -d
   ```
   This starts both the application and MySQL database.

2. **Access the API**
   - API: http://localhost:8000
   - API Documentation: http://localhost:8000/docs
   - Health Check: http://localhost:8000/health

### Running Locally

1. **Start the database**
   ```bash
   docker compose up -d db
   ```

2. **Run the web server**
   ```bash
   uv run python -m app.main
   ```

3. **Run the CLI**
   ```bash
   uv run python -m app.cli
   ```

## Configuration

The application uses YAML-based configuration with environment variable overrides.

### Configuration Files

- `infrastructure/settings/settings.yaml` - Base configuration
- Environment variables with `AWSAGENT_` prefix override YAML settings

### Key Configuration Sections

```yaml
database:
  host: localhost
  port: 3306
  user: awsagent
  database: awsagent
  password: password
  driver: mysql+aiomysql
  pool_size: 10

aws:
  region: us-east-1
  # Optional role assumption
  target_role:
    role_arn: "arn:aws:iam::123456789012:role/EC2ReadRole"
    external_id: "optional-external-id"

http:
  host: "0.0.0.0"
  port: 8000
  debug: false

logging:
  level: INFO
  format: json
```

### Environment Variable Examples

```bash
# Database configuration
export AWSAGENT_DATABASE__HOST=prod-db.example.com
export AWSAGENT_DATABASE__PASSWORD=secure_password

# AWS configuration
export AWSAGENT_AWS__REGION=us-west-2
export AWSAGENT_AWS__TARGET_ROLE__ROLE_ARN=arn:aws:iam::123456789012:role/EC2ReadRole

# HTTP configuration
export AWSAGENT_HTTP__PORT=8080
```

## API Endpoints

### Health Check
```http
GET /health
```
Returns database connectivity status.

### EC2 Instances
```http
GET /instances?instance_type=t2.micro&instance_type=t3.small
```
Retrieves EC2 instances with optional filtering by instance types.

**Query Parameters:**
- `instance_type` (optional, multiple): Filter by EC2 instance types

**Response Example:**
```json
{
  "instances": [
    {
      "InstanceId": "i-1234567890abcdef0",
      "InstanceType": "t2.micro",
      "State": {"Name": "running"},
      "LaunchTime": "2024-01-01T12:00:00Z",
      "PublicIpAddress": "203.0.113.1",
      "PrivateIpAddress": "10.0.1.100"
    }
  ]
}
```

## CLI Usage

The CLI tool provides the same EC2 collection functionality as the API:

```bash
# Basic usage
uv run python -m app.cli

# With custom configuration
AWSAGENT_CLI__EC2_FILTER='["t2.*", "t3.*"]' uv run python -m app.cli
```

## Development

### Available Tasks

Using [Task](https://taskfile.dev/) for automation:

```bash
# Run tests
task test

# Start web server
task run-web

# Database operations
task db:up
task db:down

# Docker operations
task docker:build
task docker:up
task docker:down
```

### Manual Commands

```bash
# Run tests
uv run pytest

# Start development server
uv run python -m app.main

# Run CLI
uv run python -m app.cli

# Code formatting and linting
uv run ruff check
uv run ruff format
```

### Testing

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=app

# Run specific test file
uv run pytest tests/infrastructure/database/
```

## Architecture

### Clean Architecture Layers

1. **Application Layer** (`app/`): Contains the main application logic, API endpoints, and CLI interface
2. **Domain Layer** (`domain/`): Contains business logic and interfaces
3. **Infrastructure Layer** (`infrastructure/`): Contains external service integrations (AWS, database, logging)

### Key Components

- **EC2Manager**: Handles AWS EC2 API interactions with role assumption support
- **HealthRepository**: Database health checking functionality
- **Settings Management**: YAML + environment variable configuration
- **Structured Logging**: Request correlation and structured log output
- **Async Database**: SQLAlchemy async integration with connection pooling

## AWS Permissions

The application requires the following AWS IAM permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances",
        "ec2:DescribeInstanceTypes"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Resource": "arn:aws:iam::*:role/*"
    }
  ]
}
```

## Security Considerations

- Use IAM roles instead of access keys when possible
- Configure least-privilege permissions
- Use environment variables for sensitive configuration
- Enable SSL/TLS for database connections in production
- Consider using AWS Secrets Manager for credential management

## Monitoring and Logging

- Structured JSON logging with correlation IDs
- Health check endpoints for monitoring
- Request/response logging middleware
- Database connection health monitoring
- AWS operation logging with error handling

## Deployment

### Production Deployment

1. **Build the Docker image**
   ```bash
   docker compose build
   ```

2. **Deploy with production configuration**
   ```bash
   # Set production environment variables
   export AWSAGENT_DATABASE__HOST=prod-db.example.com
   export AWSAGENT_DATABASE__PASSWORD=secure_password
   export AWSAGENT_HTTP__DEBUG=false
   
   # Deploy
   docker compose up -d
   ```

3. **Monitor health**
   ```bash
   curl http://localhost:8000/healthz
   ```

### Environment-Specific Configurations

Create environment-specific configuration files or use environment variables to override settings for different deployment environments (development, staging, production).
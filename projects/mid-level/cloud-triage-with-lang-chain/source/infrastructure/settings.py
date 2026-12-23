"""Configuration read from environment variables.

Locally they come from `.env`. On AWS, ECS injects them: secrets from
Secrets Manager, the webhook URL from the SSM Parameter Store.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["local", "dev", "staging", "prod"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Environment = "local"
    log_level: str = "INFO"

    # Access key (X-API-Key). The previous key is accepted only during a rotation.
    api_key: SecretStr
    api_key_previous: SecretStr | None = None
    api_rate_limit_per_minute: int = 60

    # Postgres
    db_host: str = "localhost"
    db_port: int = 5440
    db_name: str = "cloud_triage"
    db_user: str = "cloud_triage"
    db_password: SecretStr = SecretStr("cloud_triage")
    db_pool_max: int = 10
    # RDS forces TLS (rds.force_ssl=1); AWS environments set "require".
    db_sslmode: Literal["disable", "prefer", "require", "verify-full"] = "prefer"

    # Redis
    redis_url: str = "redis://localhost:6390/0"
    cache_ttl_seconds: int = 3600

    # SQS (ElasticMQ locally)
    aws_region: str = "sa-east-1"
    sqs_endpoint_url: str | None = None
    sqs_queue_url: str
    sqs_dlq_url: str
    sqs_visibility_seconds: int = 120

    # Models
    model_mode: Literal["real", "fake"] = "real"
    deepseek_api_key: SecretStr | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-flash"
    openai_api_key: SecretStr | None = None
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    model_timeout_seconds: float = 60
    classify_max_tokens: int = 300
    answer_max_tokens: int = 700
    output_retries: int = 2
    # 30% of the provider limits, split dev 15%, staging 10%, prod 5%.
    deepseek_max_concurrency: int = 375
    openai_max_rpm: int = 450
    openai_max_tpm: int = 150_000

    # Webhook
    webhook_url: str
    webhook_hmac_secret: SecretStr

    # Sanitizer: in-process, or the serverless function on AWS
    sanitizer: Literal["inprocess", "lambda"] = "inprocess"
    sanitizer_function_name: str | None = None

    # Worker
    worker_concurrency: int = Field(default=4, ge=1)
    sweep_interval_seconds: int = 60

    @property
    def database_conninfo(self) -> str:
        return (
            f"host={self.db_host} port={self.db_port} dbname={self.db_name} "
            f"user={self.db_user} password={self.db_password.get_secret_value()} "
            f"sslmode={self.db_sslmode}"
        )

    @property
    def accepted_api_keys(self) -> list[str]:
        keys = [self.api_key.get_secret_value()]
        if self.api_key_previous and self.api_key_previous.get_secret_value():
            keys.append(self.api_key_previous.get_secret_value())
        return keys

    @model_validator(mode="after")
    def _check(self) -> "Settings":
        if self.model_mode == "fake" and self.environment != "local":
            raise ValueError("MODEL_MODE=fake is only allowed when ENVIRONMENT=local")
        if self.model_mode == "real":
            missing = [
                name
                for name, value in (("DEEPSEEK_API_KEY", self.deepseek_api_key), ("OPENAI_API_KEY", self.openai_api_key))
                if value is None or not value.get_secret_value()
            ]
            if missing:
                raise ValueError(f"missing {', '.join(missing)} (or use MODEL_MODE=fake locally)")
        if not self.webhook_url.startswith("https://") and not (
            self.environment == "local" and self.webhook_url.startswith("http://")
        ):
            raise ValueError("WEBHOOK_URL must use https (http only for a local receiver)")
        if len(self.api_key.get_secret_value()) < 32:
            raise ValueError("API_KEY must have at least 32 characters")
        if self.sanitizer == "lambda" and not self.sanitizer_function_name:
            raise ValueError("SANITIZER_FUNCTION_NAME is required when SANITIZER=lambda")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]

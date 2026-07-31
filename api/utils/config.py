from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    app_name: str = "Agentic Data Platform API"
    app_version: str = "1.0.0"

    postgres_host: str
    postgres_port: int
    postgres_db: str
    postgres_user: str
    postgres_password: str

    # Optional: unused by contexts that never touch Spark (API, Alembic)
    iceberg_catalog_host: str | None = None
    iceberg_catalog_port: int | None = None
    iceberg_catalog_db: str | None = None
    iceberg_catalog_user: str | None = None
    iceberg_catalog_password: str | None = None

    minio_endpoint: str | None = None
    minio_access_key: str | None = None
    minio_secret_key: str | None = None
    minio_bucket: str | None = None

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg2://"
            f"{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}"
            f"/{self.postgres_db}"
        )

    @property
    def postgres_jdbc_url(self) -> str:
        return f"jdbc:postgresql://{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"

    @property
    def iceberg_catalog_jdbc_url(self) -> str:
        if not all([self.iceberg_catalog_host, self.iceberg_catalog_port, self.iceberg_catalog_db]):
            raise RuntimeError(
                "ICEBERG_CATALOG_HOST/PORT/DB are not set - required to build a Spark session"
            )
        return f"jdbc:postgresql://{self.iceberg_catalog_host}:{self.iceberg_catalog_port}/{self.iceberg_catalog_db}"


settings = Settings()

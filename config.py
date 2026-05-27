from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    POSTGRES_USERNAME: str
    POSTGRES_PASSWORD: str
    POSTGRES_SERVER: str
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str

    OPENAI_API_KEY: str
    CHROMA_PERSIST_PATH: str = "./chroma_db"

    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    LANGFUSE_HOST: str = ""

    # Security
    # If set, POST /explore requires this value in the X-Explore-Secret header
    EXPLORE_SECRET: str = ""
    # Optional restricted DB user for the API (read-only on Olist tables).
    # Falls back to POSTGRES_USERNAME/PASSWORD if not set.
    API_DB_USERNAME: str = ""
    API_DB_PASSWORD: str = ""

    # Explorer
    API_BASE_URL: str = "http://localhost:8000"
    EXPLORER_CRON: str = "0 8 * * *"
    EXPLORER_HYPOTHESIS_COUNT: int = 20
    EXPLORER_SELECT_TOP_K: int = 5
    EXPLORER_INSIGHT_THRESHOLD: float = 6.5

    @property
    def langfuse_enabled(self) -> bool:
        return bool(self.LANGFUSE_PUBLIC_KEY and self.LANGFUSE_SECRET_KEY and self.LANGFUSE_HOST)

    @computed_field
    @property
    def DATABASE_URL(self) -> str:
        user = self.API_DB_USERNAME or self.POSTGRES_USERNAME
        password = self.API_DB_PASSWORD or self.POSTGRES_PASSWORD
        return (
            f"postgresql+asyncpg://{user}:{password}"
            f"@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @computed_field
    @property
    def SYNC_DATABASE_URL(self) -> str:
        return (
            f"postgresql://{self.POSTGRES_USERNAME}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )


settings = Settings()

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AI Voice Evaluation System"
    app_version: str = "1.0.0"
    database_url: str = "postgresql+psycopg://voiceeval:voiceeval_local_dev@localhost:5433/voiceeval"
    cors_origins: str = "http://localhost:5201,http://127.0.0.1:5201,http://localhost:5173,http://127.0.0.1:5173"

    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()

from pydantic_settings import BaseSettings, SettingsConfigDict


# postgresql://priyanshoon:postgres@localhost:5432/assignment
class Settings(BaseSettings):
    app_name: str = "SkillBridge API"
    database_url: str = (
        "postgresql+psycopg://priyanshoon:postgres@localhost:5432/assignment"
    )
    jwt_secret_key: str = "change-me-in-env"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24
    monitoring_api_key: str = "monitoring-local-test-key"
    monitoring_token_expire_minutes: int = 60

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )


settings = Settings()

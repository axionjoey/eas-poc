from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://eas:eas@db:5432/eas"
    verify_ssl: bool = True

    # Email management
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-4-5"
    ai_classify: bool = False            # AI-classify inbox messages unmatched by rules
    rules_poll_enabled: bool = True
    rules_poll_seconds: int = 300

    class Config:
        env_file = ".env"


settings = Settings()

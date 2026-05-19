from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://eas:eas@db:5432/eas"
    verify_ssl: bool = True

    class Config:
        env_file = ".env"


settings = Settings()

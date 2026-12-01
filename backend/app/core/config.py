from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    database_url: str = "sqlite:///./freshscan.db"
    cors_origins: str = ("http://localhost:3000,http://127.0.0.1:3000,"
                         "http://localhost:3002,http://127.0.0.1:3002")
    gemini_api_key: str = ""
    max_upload_mb: int = 10
    upload_dir: str = "uploads"
    yolo_model_path: str = ""
    max_files_per_scan: int = 10
    rate_limit_per_min: int = 90
    gemini_model: str = "gemini-3.1-flash-lite"
    yolo_tiling: bool = True

    @property
    def cors_list(self) -> list:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
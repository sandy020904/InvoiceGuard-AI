from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    ai_provider: Literal["openrouter", "gemini"] | None = None
    openrouter_api_key: SecretStr = SecretStr("")
    openrouter_base_url: Literal["https://openrouter.ai/api/v1"] = "https://openrouter.ai/api/v1"
    openrouter_model: str = "nvidia/nemotron-3.5-super-vl:free"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = ""
    database_url: str = "sqlite:///./data/invoiceguard.db"
    upload_dir: Path = Path("./data/uploads")
    max_upload_mb: int = Field(15, ge=1, le=25)
    max_pdf_pages: int = Field(10, ge=1, le=20)
    app_env: Literal["development", "production", "test"] = "development"
    clerk_display_name: str = "Demo Clerk"
    demo_user: str = "reviewer"
    demo_password: SecretStr = SecretStr("")

    @model_validator(mode="after")
    def validate_configuration(self):
        if not self.database_url.startswith("sqlite:///"):
            raise ValueError("This prototype requires a SQLite database URL.")
        if self.app_env == "production" and (
            len(self.demo_password.get_secret_value()) < 16 or not self.demo_user.strip()
        ):
            raise ValueError("Production requires DEMO_USER and DEMO_PASSWORD of at least 16 characters.")
        return self


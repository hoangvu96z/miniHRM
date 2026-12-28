"""Application settings. The only module that reads environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class ModelPrice(BaseModel):
    """USD per 1M tokens."""

    input: float
    cached_input: float
    output: float


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: str = "dev"
    database_url: str = "postgresql+psycopg://hoangvu96z@localhost:5432/minihrm"
    data_dir: Path = Path("./data")

    # Base64 urlsafe 32-byte key for Fernet, and a separate key for HMAC lookups.
    pii_key: SecretStr = SecretStr("")
    pii_hmac_key: SecretStr = SecretStr("")

    session_days: int = 14
    cookie_secure: bool = False
    allowed_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    signup_bonus_credits: int = 50

    # Upload limits
    max_file_mb: int = 15
    max_zip_mb: int = 100
    max_zip_entries: int = 500
    max_zip_uncompressed_mb: int = 500
    max_files_per_request: int = 200

    # AI providers
    deepseek_api_key: SecretStr = SecretStr("")
    deepseek_base_url: str = "https://api.deepseek.com"
    mistral_api_key: SecretStr = SecretStr("")
    # OpenAI-compatible gateway (e.g. 9router) used for "openai/..." models.
    llm_api_base: str = ""
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = "deepseek/deepseek-flash"
    llm_fallback_model: str = ""
    llm_timeout_s: float = 90.0
    llm_max_output_tokens: int = 6000
    ocr_timeout_s: float = 200.0
    ocr_max_concurrency: int = 15
    # "vision_llm": read page images with vision models through the LLM gateway (default).
    # "deepseek_api": DeepSeek OCR API (needs DEEPSEEK_API_KEY), Mistral OCR as fallback.
    ocr_provider: str = "vision_llm"
    ocr_models: list[str] = ["openai/kr/claude-haiku-5.5", "openai/dp/zai-org/glm-5.3-flash"]
    ocr_max_pages: int = 5
    ocr_image_max_px: int = 1600

    # Prices for cost tracking (USD / 1M tokens, off-peak). Peak multiplier applies to DeepSeek.
    llm_prices: dict[str, ModelPrice] = Field(
        default_factory=lambda: {
            "deepseek/deepseek-flash": ModelPrice(input=0.15, cached_input=0.003, output=0.60),
            # 9router "deepseek" combo: estimated with DeepSeek Flash list price.
            "openai/deepseek": ModelPrice(input=0.15, cached_input=0.003, output=0.60),
            "openai/kr/claude-haiku-5.5": ModelPrice(input=0.10, cached_input=0.01, output=0.50),
            "openai/dp/zai-org/glm-5.3-flash": ModelPrice(
                input=0.15, cached_input=0.03, output=0.50
            ),
        }
    )
    deepseek_peak_multiplier: float = 2.0
    deepseek_ocr_usd_per_page: float = 0.000225
    mistral_ocr_usd_per_page: float = 0.004

    worker_threads: int = 8
    scheduler_interval_s: float = 300.0
    # Email (SMTP). Empty host = log only, mark notifications "skipped".
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_from: str = "miniHRM <no-reply@minihrm.local>"
    # Zalo ZNS / OA. Empty token = Zalo notifications are "skipped".
    zalo_access_token: SecretStr = SecretStr("")
    zalo_template_id: str = ""
    worker_poll_s: float = 1.0
    task_max_attempts: int = 3
    task_lock_timeout_s: int = 600


@lru_cache
def get_settings() -> Settings:
    return Settings()

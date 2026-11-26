import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name, default)
    return value.strip() if isinstance(value, str) else value


class Settings:
    """Environment-driven configuration. Required values fail fast."""

    def __init__(self) -> None:
        self.app_name = _env("APP_NAME", "Agentic Restaurant Platform")
        self.environment = _env("ENVIRONMENT", "development")
        self.mongo_url = os.environ["MONGO_URL"]
        self.db_name = os.environ["DB_NAME"]
        self.jwt_secret = os.environ["JWT_SECRET"]
        self.jwt_expire_minutes = int(_env("JWT_EXPIRE_MINUTES", "720"))
        self.cors_origins = [o.strip() for o in _env("CORS_ORIGINS", "*").split(",") if o.strip()]
        self.admin_email = _env("ADMIN_EMAIL")
        self.admin_password = _env("ADMIN_PASSWORD")

        self.restaurant_name = _env("RESTAURANT_NAME", "[Your Restaurant Name]")
        self.currency = "INR"
        self.tax_rate_percent = float(_env("TAX_RATE_PERCENT", "5"))
        self.delivery_fee = float(_env("DELIVERY_FEE", "40"))
        self.free_delivery_threshold = float(_env("FREE_DELIVERY_THRESHOLD", "499"))

        self.llm_provider = (_env("LLM_PROVIDER", "gemini") or "gemini").lower()
        self.llm_model = _env("LLM_MODEL", "") or None
        self.gemini_api_key = _env("GEMINI_API_KEY", "") or None
        self.openai_api_key = _env("OPENAI_API_KEY", "") or None
        self.anthropic_api_key = _env("ANTHROPIC_API_KEY", "") or None
        self.ollama_base_url = _env("OLLAMA_BASE_URL", "") or None
        self.llm_timeout_seconds = float(_env("LLM_TIMEOUT_SECONDS", "45"))
        self.llm_max_retries = int(_env("LLM_MAX_RETRIES", "2"))
        self.agent_max_steps = int(_env("AGENT_MAX_STEPS", "6"))
        self.chat_history_limit = int(_env("CHAT_HISTORY_LIMIT", "20"))

        self.embedding_provider = (_env("EMBEDDING_PROVIDER", "gemini") or "gemini").lower()
        self.embedding_model = _env("EMBEDDING_MODEL", "") or None
        self.vector_store = (_env("VECTOR_STORE", "mongo") or "mongo").lower()

        self.rate_limit_per_minute = int(_env("RATE_LIMIT_PER_MINUTE", "240"))
        self.chat_rate_limit_per_minute = int(_env("CHAT_RATE_LIMIT_PER_MINUTE", "20"))
        self.auth_rate_limit_per_minute = int(_env("AUTH_RATE_LIMIT_PER_MINUTE", "20"))
        self.db_max_pool_size = int(_env("DB_MAX_POOL_SIZE", "200"))


settings = Settings()

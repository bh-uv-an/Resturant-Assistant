from langchain_core.language_models.chat_models import BaseChatModel

from app.core.config import settings


class LLMConfigurationError(Exception):
    pass


DEFAULT_MODELS = {
    "gemini": "gemini-2.0-flash",
    "openai": "gpt-4.1-mini",
    "anthropic": "claude-sonnet-4-5",
    "ollama": "llama3.1",
}

_cache: dict[tuple[str, str, str | None], BaseChatModel] = {}


def create_chat_model(name: str | None = None) -> BaseChatModel:
    provider = (name or settings.llm_provider).lower()
    if provider not in DEFAULT_MODELS:
        raise LLMConfigurationError(
            f"Unknown LLM_PROVIDER '{provider}'. Choose one of: {', '.join(DEFAULT_MODELS)}"
        )

    model_name = settings.llm_model or DEFAULT_MODELS[provider]
    timeout = settings.llm_timeout_seconds
    retries = settings.llm_max_retries

    try:
        if provider == "gemini":
            if not settings.gemini_api_key:
                raise LLMConfigurationError("GEMINI_API_KEY is not configured")
            from langchain_google_genai import ChatGoogleGenerativeAI

            return ChatGoogleGenerativeAI(
                model=model_name,
                google_api_key=settings.gemini_api_key,
                temperature=0.3,
                timeout=timeout,
                max_retries=retries,
            )
        if provider == "openai":
            if not settings.openai_api_key:
                raise LLMConfigurationError("OPENAI_API_KEY is not configured")
            from langchain_openai import ChatOpenAI

            return ChatOpenAI(
                model=model_name,
                api_key=settings.openai_api_key,
                temperature=0.3,
                reasoning_effort="none",
                timeout=timeout,
                max_retries=retries,
            )
        if provider == "anthropic":
            if not settings.anthropic_api_key:
                raise LLMConfigurationError("ANTHROPIC_API_KEY is not configured")
            from langchain_anthropic import ChatAnthropic

            return ChatAnthropic(
                model=model_name,
                api_key=settings.anthropic_api_key,
                temperature=0.3,
                max_tokens=1500,
                timeout=timeout,
                max_retries=retries,
            )

        if not settings.ollama_base_url:
            raise LLMConfigurationError("OLLAMA_BASE_URL is not configured")
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=model_name,
            base_url=settings.ollama_base_url,
            temperature=0.3,
            client_kwargs={"timeout": timeout},
        )
    except ImportError as exc:
        raise LLMConfigurationError(
            f"LangChain integration for '{provider}' is not installed"
        ) from exc


def get_chat_model() -> BaseChatModel:
    provider = settings.llm_provider
    model_name = settings.llm_model or DEFAULT_MODELS.get(provider, "")
    base_url = settings.ollama_base_url if provider == "ollama" else None
    key = (provider, model_name, base_url)
    if key not in _cache:
        _cache[key] = create_chat_model(provider)
    return _cache[key]


def reset_model_cache() -> None:
    _cache.clear()

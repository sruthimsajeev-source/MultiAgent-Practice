from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # OpenRouter (OpenAI-compatible). If set, used before direct OpenAI / Ollama.
    openrouter_api_key: str | None = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_http_referer: str | None = None
    openrouter_app_title: str | None = None

    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    ollama_base_url: str | None = None

    data_dir: Path = Path(".testagent_data")
    output_dir: Path = Path("generated_tests")

    # Jira Cloud / Server (REST API v3). Use API token + email for Cloud.
    jira_host: str | None = None
    jira_email: str | None = None
    jira_api_token: str | None = None
    jira_acceptance_criteria_field: str | None = None


settings = Settings()

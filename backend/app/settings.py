from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class JudgeSettings(BaseSettings):
    app_dir: Path = Path(__file__).resolve().parent
    judge_prompt_path: Path = app_dir / "prompts" / "judge_system_prompt_probs_reasoning.txt"

    model: str | None = Field(default=None)
    base_url: str = Field(default="https://api.openai.com/v1")
    api_key: str | None = Field(default=None)
    verify_ssl: bool = Field(default=True)
    max_tokens: int = Field(default=1024)
    temperature: float | None = Field(default=None)
    top_p: float | None = Field(default=None)
    use_reasoning: bool = Field(default=False)

    model_config = SettingsConfigDict(
        env_prefix="OPENAI_JUDGE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


judge_settings = JudgeSettings()


class DatabaseSettings(BaseSettings):
    url: str = Field(
        default="postgresql+psycopg://postgres:postgres@db:5432/pharmacist",
        validation_alias="DATABASE_URL",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


database_settings = DatabaseSettings()

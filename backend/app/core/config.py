from functools import lru_cache
from typing import Optional

from pathlib import Path

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings

# Repo root (the folder that has .env, alembic.ini, backend/, frontend/).
# Fixed paths, so the settings are the same whether you start from the root or from backend/.
ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "AI Teaching Assistant"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "change-me-in-production"

    # Database
    DATABASE_URL: str = (
        "postgresql://postgres:password@localhost:5432/ai_teaching_assistant"
    )

    # JWT
    JWT_SECRET_KEY: str = "change-me-jwt-secret"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # LLM Providers
    GROQ_API_KEY: Optional[str] = None
    GOOGLE_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    NVIDIA_API_KEY: Optional[str] = None
    DEFAULT_LLM_PROVIDER: str = "groq"  # groq | gemini | nvidia | openai
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    GEMINI_MODEL: str = "gemini-2.5-flash"
    NVIDIA_MODEL: str = "meta/llama-3.3-70b-instruct"
    OPENAI_MODEL: str = "gpt-4o-mini"
    LLM_MAX_RETRIES: int = 3
    # Room for the whole answer. Reasoning models (openai/gpt-oss) also spend tokens thinking,
    # and a quiz of many questions stopped half-way at the provider's default limit.
    LLM_MAX_TOKENS: int = 16384
    # For reasoning models on Groq (openai/gpt-oss-*): low | medium | high. Low keeps tokens for the answer.
    GROQ_REASONING_EFFORT: str = "low"
    LLM_TIMEOUT_SECONDS: int = 90

    # Accounts
    # Doctors and TAs need this code to sign up. Empty = only students can sign up.
    TEACHER_INVITE_CODE: Optional[str] = None
    # Demo only: a new account joins every existing course with its account role.
    AUTO_ENROLL_ON_SIGNUP: bool = True

    # Embeddings
    EMBEDDING_MODEL: str = "models/gemini-embedding-001"

    # Chroma
    CHROMA_PERSIST_DIRECTORY: str = "./chroma_db"

    # File Storage
    UPLOAD_DIR: str = "./uploads"
    MAX_FILE_SIZE_MB: int = 50

    # LangSmith
    LANGCHAIN_TRACING_V2: bool = False
    LANGCHAIN_API_KEY: Optional[str] = None
    LANGCHAIN_PROJECT: str = "ai-teaching-assistant"

    # ------------------------------------------------------------------
    # Names used by the Backend code (Role 3, Mohamed). Read from the same .env
    # keys as above, so there is one value for each setting.
    # ------------------------------------------------------------------
    app_name: str = Field(default="AI Teaching Assistant", validation_alias=AliasChoices("APP_NAME", "app_name"))
    secret_key: str = Field(default="change-me-jwt-secret", validation_alias=AliasChoices("JWT_SECRET_KEY", "secret_key"))
    algorithm: str = Field(default="HS256", validation_alias=AliasChoices("JWT_ALGORITHM", "algorithm"))
    access_token_expire_minutes: int = Field(default=60, validation_alias=AliasChoices("ACCESS_TOKEN_EXPIRE_MINUTES", "access_token_expire_minutes"))
    refresh_token_expire_days: int = Field(default=30, validation_alias=AliasChoices("REFRESH_TOKEN_EXPIRE_DAYS", "refresh_token_expire_days"))
    upload_dir: str = Field(default="./uploads", validation_alias=AliasChoices("UPLOAD_DIR", "upload_dir"))
    max_upload_mb: int = Field(default=20, validation_alias=AliasChoices("MAX_FILE_SIZE_MB", "max_upload_mb"))

    @field_validator("CHROMA_PERSIST_DIRECTORY", "UPLOAD_DIR", "upload_dir")
    @classmethod
    def _from_repo_root(cls, value: str) -> str:
        """Relative folders are relative to the repo root, not to where the server was started."""
        path = Path(value)
        return str(path if path.is_absolute() else (ROOT_DIR / path).resolve())

    class Config:
        env_file = str(ROOT_DIR / ".env")
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

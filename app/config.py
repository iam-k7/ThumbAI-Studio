from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Valid AI providers accepted by the API
VALID_PROVIDERS: frozenset[str] = frozenset({"auto", "gemini", "huggingface", "replicate"})


class Settings(BaseSettings):
    # ── App ────────────────────────────────────────────────────────────────────
    app_name: str = Field(
        default="ThumbAI Studio",
        validation_alias=AliasChoices("APP_NAME", "AI_THUMBNAIL_APP_NAME"),
    )

    # ── Gemini (text prompt optimizer + image generation) ─────────────────────
    gemini_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("GEMINI_API_KEY", "AI_THUMBNAIL_GEMINI_API_KEY"),
    )
    # Text model for prompt generation
    gemini_model: str = Field(default="gemini-2.0-flash")
    # Image generation model
    gemini_image_model: str = Field(
        default="imagen-3.0-generate-002",
        validation_alias=AliasChoices("GEMINI_IMAGE_MODEL", "AI_THUMBNAIL_GEMINI_IMAGE_MODEL"),
    )
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"

    # ── Hugging Face ───────────────────────────────────────────────────────────
    hf_token: str | None = Field(
        default=None,
        validation_alias=AliasChoices("HF_TOKEN", "HF_API_TOKEN", "AI_THUMBNAIL_HF_TOKEN"),
    )
    hf_model: str = Field(
        default="black-forest-labs/FLUX.1-schnell",
        validation_alias=AliasChoices("HF_MODEL", "AI_THUMBNAIL_HF_MODEL"),
    )
    hf_base_url: str = "https://api-inference.huggingface.co/models"

    # ── Replicate ──────────────────────────────────────────────────────────────
    replicate_api_token: str | None = Field(
        default=None,
        validation_alias=AliasChoices("REPLICATE_API_TOKEN", "AI_THUMBNAIL_REPLICATE_API_TOKEN"),
    )
    replicate_model: str = Field(
        default="stability-ai/sdxl",
        validation_alias=AliasChoices("REPLICATE_MODEL", "AI_THUMBNAIL_REPLICATE_MODEL"),
    )
    replicate_base_url: str = "https://api.replicate.com/v1"

    # ── Provider routing ───────────────────────────────────────────────────────
    ai_provider: str = Field(
        default="auto",
        validation_alias=AliasChoices("AI_PROVIDER", "AI_THUMBNAIL_AI_PROVIDER"),
    )

    # ── Output settings ────────────────────────────────────────────────────────
    output_dir: Path = Field(
        default=Path("outputs/thumbnails"),
        validation_alias=AliasChoices("OUTPUT_DIR", "AI_THUMBNAIL_OUTPUT_DIR"),
    )
    target_width: int = 1280
    target_height: int = 720
    jpeg_quality: int = 92
    max_variations: int = Field(
        default=3,
        validation_alias=AliasChoices("MAX_IMAGES", "AI_THUMBNAIL_MAX_IMAGES"),
    )

    # ── Networking ─────────────────────────────────────────────────────────────
    request_timeout_seconds: float = Field(
        default=120.0,
        validation_alias=AliasChoices("TIMEOUT", "AI_THUMBNAIL_TIMEOUT"),
    )
    poll_interval_seconds: float = 1.5
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:8501",
            "http://127.0.0.1:8501",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ]
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Validators ─────────────────────────────────────────────────────────────
    @field_validator(
        "app_name",
        "gemini_model",
        "gemini_image_model",
        "gemini_base_url",
        "hf_model",
        "hf_base_url",
        "replicate_model",
        "replicate_base_url",
        "ai_provider",
        mode="before",
    )
    @classmethod
    def normalize_string(cls, value: str) -> str:
        return str(value).strip()

    @field_validator("ai_provider")
    @classmethod
    def validate_provider(cls, value: str) -> str:
        normalized = value.lower()
        if normalized not in VALID_PROVIDERS:
            raise ValueError(
                f"AI_PROVIDER must be one of: {', '.join(sorted(VALID_PROVIDERS))}."
            )
        return normalized

    # ── Properties ─────────────────────────────────────────────────────────────
    @property
    def outputs_mount_url(self) -> str:
        return "/outputs/thumbnails"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    return settings

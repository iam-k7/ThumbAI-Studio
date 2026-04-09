from typing import Literal

from pydantic import BaseModel, Field


class GenerateThumbnailRequest(BaseModel):
    """Request body for JSON-based thumbnail generation."""

    prompt: str = Field(
        min_length=5,
        max_length=600,
        description="Describe the thumbnail idea (topic, emotion, story).",
    )
    style: str = Field(
        default="social",
        min_length=3,
        max_length=32,
        description="Visual style preset: gaming, tech, fitness, social, kids, business, finance.",
    )
    provider: Literal["auto", "gemini", "huggingface", "replicate"] = Field(
        default="auto",
        description="Image generation provider. 'auto' tries providers in priority order.",
    )
    # Optional base64-encoded sketch or reference photo for composition guidance
    sketch_b64: str | None = Field(
        default=None,
        description="Base64-encoded PNG/JPEG sketch or reference image to guide composition.",
    )
    # Optional bold text to burn onto the finished thumbnail
    thumbnail_text: str | None = Field(
        default=None,
        max_length=80,
        description="Short bold text to overlay on the generated thumbnail (e.g. 'INSANE TRICK').",
    )


class GenerateThumbnailResponse(BaseModel):
    """Response containing generated thumbnail paths and metadata."""

    images: list[str] = Field(
        min_length=1,
        description="Relative paths to generated thumbnail images (served via /outputs).",
    )
    provider_used: str = Field(
        default="unknown",
        description="The AI provider that successfully generated the images.",
    )
    prompt_provider: str = Field(
        default="fallback",
        description="The provider used for prompt optimization (gemini | fallback).",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Non-fatal warnings (e.g. partial provider failures).",
    )

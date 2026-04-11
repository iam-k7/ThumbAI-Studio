"""
ThumbnailStudioService — orchestrates the full thumbnail generation pipeline.

Pipeline:
  1. Resolve style preset from request
  2. Gemini prompt optimizer → 3 diverse image prompts
  3. Route each prompt to the correct image provider (Gemini / HF / Replicate)
  4. Post-process each image (contrast, brightness, text-safe blur area)
  5. Optionally burn overlay text onto the finished thumbnail
  6. Return paths + metadata
"""

import asyncio
import logging
from typing import Literal

from app.config import Settings
from app.schemas.thumbnail import GenerateThumbnailRequest, GenerateThumbnailResponse
from app.services.gemini_service import GeminiPromptService
from app.services.huggingface_service import HuggingFaceThumbnailService
from app.services.overlay_service import TextOverlayService
from app.services.postprocess_service import PostProcessingService
from app.services.style_service import StylePreset, StyleService

logger = logging.getLogger(__name__)

Provider = Literal["huggingface"]


class ThumbnailStudioService:
    """End-to-end thumbnail generation: prompt → image → postprocess → overlay."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.style_service = StyleService()
        self.prompt_optimizer = GeminiPromptService(settings, self.style_service)
        self.huggingface_service = HuggingFaceThumbnailService(settings)
        self.postprocessor = PostProcessingService(settings)
        self.overlay_service = TextOverlayService(settings)

    # ── Public API ──────────────────────────────────────────────────────────────

    async def generate_thumbnail_set(
        self,
        request: GenerateThumbnailRequest,
    ) -> GenerateThumbnailResponse:
        """
        Generate 3 diverse thumbnail variations for a single user request.

        Each variation uses a distinct composition (close-up / half-body / wide).
        The provider is selected per-request via request.provider.
        """
        style_preset = self.style_service.get_style(request.style)

        # Step 1: Optimize prompts via Gemini
        prompt_result = await self.prompt_optimizer.generate_prompts(
            user_prompt=request.prompt,
            style_preset=style_preset,
            sketch_b64=request.sketch_b64,
        )

        # Provider is now solely huggingface
        images: list[str] = []
        failures: list[str] = []

        # Step 2: Generate each variation concurrently (up to max_variations)
        tasks = [
            self._call_provider(
                prompt=prompt,
                style=style_preset.name,
                index=idx,
                sketch_b64=request.sketch_b64,
            )
            for idx, prompt in enumerate(prompt_result.prompts[: self.settings.max_variations], start=1)
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, Exception):
                failures.append(str(result))
            else:
                image_path = result
                images.append(image_path)

        if not images:
            summary = failures[0] if failures else "No thumbnails were generated."
            raise RuntimeError(f"Thumbnail generation failed: {summary}")

        if failures:
            logger.warning(
                "%d variation(s) failed: %s", len(failures), " | ".join(failures)
            )

        all_warnings = list(prompt_result.warnings)
        if failures:
            all_warnings.append(
                f"{len(failures)} of {len(tasks)} variation(s) could not be generated."
            )

        return GenerateThumbnailResponse(
            images=images,
            provider_used="huggingface",
            prompt_provider=prompt_result.provider,
            warnings=all_warnings,
        )

    # ── Private helpers ─────────────────────────────────────────────────────────

    async def _call_provider(
        self,
        prompt: str,
        style: str,
        index: int,
        sketch_b64: str | None,
    ) -> str:
        """Dispatch to the Huggingface image generation service."""
        try:
            image_path = await self.huggingface_service.generate_thumbnail(
                prompt=prompt,
                style=style,
                index=index,
            )
            if image_path and image_path.endswith(".jpg"):
                return image_path
            raise RuntimeError("Huggingface returned invalid image path")
        except Exception as exc:
            logger.warning(
                "Huggingface failed for variation %d: %s", index, exc
            )
            error_str = str(exc)
            clean_msg = error_str
            
            if "402 Payment Required" in error_str:
                clean_msg = "Out of credits / Payment required"
            elif "404 Not Found" in error_str:
                clean_msg = "Model access denied or endpoint not found"
            elif "410" in error_str or "no longer available" in error_str:
                clean_msg = "Model is not available on the free inference API"
            elif "429 Too Many Requests" in error_str or "rate limit" in error_str.lower():
                clean_msg = "API rate limit reached"
            elif "unauthorized" in error_str.lower() or "401" in error_str:
                clean_msg = "Invalid API key"

            raise RuntimeError(f"Huggingface ({clean_msg})")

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
from app.services.gemini_image_service import GeminiImageService
from app.services.gemini_service import GeminiPromptService
from app.services.huggingface_service import HuggingFaceThumbnailService
from app.services.overlay_service import TextOverlayService
from app.services.postprocess_service import PostProcessingService
from app.services.replicate_service import ReplicateThumbnailService
from app.services.style_service import StylePreset, StyleService

logger = logging.getLogger(__name__)

Provider = Literal["gemini", "huggingface", "replicate"]


class ThumbnailStudioService:
    """End-to-end thumbnail generation: prompt → image → postprocess → overlay."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.style_service = StyleService()
        self.prompt_optimizer = GeminiPromptService(settings, self.style_service)
        self.gemini_image_service = GeminiImageService(settings)
        self.huggingface_service = HuggingFaceThumbnailService(settings)
        self.replicate_service = ReplicateThumbnailService(settings)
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

        # Determine provider order for this request
        provider_order = self._resolve_provider_order(request.provider)

        images: list[str] = []
        failures: list[str] = []
        provider_used = "unknown"

        # Step 2: Generate each variation concurrently (up to max_variations)
        tasks = [
            self._generate_with_fallback(
                prompt=prompt,
                style=style_preset,
                index=idx,
                provider_order=provider_order,
                sketch_b64=request.sketch_b64,
            )
            for idx, prompt in enumerate(prompt_result.prompts[: self.settings.max_variations], start=1)
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, Exception):
                failures.append(str(result))
            else:
                image_path, used_provider = result
                images.append(image_path)
                provider_used = used_provider  # last successful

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
            provider_used=provider_used,
            prompt_provider=prompt_result.provider,
            warnings=all_warnings,
        )

    # ── Private helpers ─────────────────────────────────────────────────────────

    async def _generate_with_fallback(
        self,
        prompt: str,
        style: StylePreset,
        index: int,
        provider_order: list[Provider],
        sketch_b64: str | None,
    ) -> tuple[str, str]:
        """
        Try each provider in order and return the first successful image path
        along with the name of the provider that succeeded.
        """
        provider_errors: list[str] = []

        for provider in provider_order:
            try:
                image_path = await self._call_provider(
                    provider=provider,
                    prompt=prompt,
                    style=style.name,
                    index=index,
                    sketch_b64=sketch_b64,
                )
                if image_path and image_path.endswith(".jpg"):
                    return image_path, provider
                provider_errors.append(f"{provider}: returned invalid image path")
            except Exception as exc:
                logger.warning(
                    "Provider '%s' failed for variation %d: %s", provider, index, exc
                )
                provider_errors.append(f"{provider}: {exc}")

        raise RuntimeError(
            "All providers failed for variation "
            f"{index}. Details: {' | '.join(provider_errors)}"
        )

    async def _call_provider(
        self,
        provider: Provider,
        prompt: str,
        style: str,
        index: int,
        sketch_b64: str | None,
    ) -> str:
        """Dispatch to the correct image generation service."""
        if provider == "gemini":
            return await self.gemini_image_service.generate_thumbnail(
                prompt=prompt,
                style=style,
                index=index,
                sketch_b64=sketch_b64,
            )
        if provider == "huggingface":
            return await self.huggingface_service.generate_thumbnail(
                prompt=prompt,
                style=style,
                index=index,
            )
        if provider == "replicate":
            return await self.replicate_service.generate_thumbnail(
                prompt=prompt,
                style=style,
                index=index,
            )
        raise ValueError(f"Unknown provider: {provider!r}")

    def _resolve_provider_order(self, request_provider: str) -> list[Provider]:
        """
        Determine provider attempt order.

        - Explicit provider ("gemini" / "huggingface" / "replicate"): use only that.
        - "auto": use settings.ai_provider if set, else try all in priority order.
        """
        if request_provider != "auto":
            return [request_provider]  # type: ignore[list-item]

        # Respect the global AI_PROVIDER setting
        cfg = self.settings.ai_provider
        if cfg == "gemini":
            return ["gemini"]
        if cfg == "huggingface":
            return ["huggingface"]
        if cfg == "replicate":
            return ["replicate"]

        # True auto fallback: prefer Gemini if key is set, then HF, then Replicate
        order: list[Provider] = []
        if self.settings.gemini_api_key:
            order.append("gemini")
        if self.settings.hf_token:
            order.append("huggingface")
        if self.settings.replicate_api_token:
            order.append("replicate")

        # Always have at least one entry to produce a meaningful error
        return order or ["huggingface", "replicate"]

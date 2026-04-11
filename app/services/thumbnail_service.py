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

from app.services.huggingface_service import HuggingFaceThumbnailService
from app.services.overlay_service import TextOverlayService
from app.services.postprocess_service import PostProcessingService
from app.services.style_service import StylePreset, StyleService
from app.services.ollama_service import OllamaService

logger = logging.getLogger(__name__)

Provider = Literal["huggingface"]


class ThumbnailStudioService:
    """End-to-end thumbnail generation: prompt → image → postprocess → overlay."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.style_service = StyleService()
        self.huggingface_service = HuggingFaceThumbnailService(settings)
        self.postprocessor = PostProcessingService(settings)
        self.overlay_service = TextOverlayService(settings)
        self.ollama_service = OllamaService(settings)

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

        thumbnail_text = request.thumbnail_text
        if not thumbnail_text:
            extracted_text = await self.ollama_service.extract_thumbnail_text(request.prompt)
            if extracted_text:
                thumbnail_text = extracted_text

        prompts = self.style_service.build_prompt_variations(
            user_prompt=request.prompt,
            style_preset=style_preset,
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
                thumbnail_text=thumbnail_text,
            )
            for idx, prompt in enumerate(prompts[: self.settings.max_variations], start=1)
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

        all_warnings = []

        return GenerateThumbnailResponse(
            images=images,
            provider_used="huggingface",
            prompt_provider="direct",
            warnings=all_warnings,
        )

    # ── Private helpers ─────────────────────────────────────────────────────────

    async def _call_provider(
        self,
        prompt: str,
        style: str,
        index: int,
        sketch_b64: str | None,
        thumbnail_text: str | None = None,
    ) -> str:
        """Dispatch to the Huggingface image generation service."""
        try:
            image_path = await self.huggingface_service.generate_thumbnail(
                prompt=prompt,
                style=style,
                index=index,
            )
            if not (image_path and image_path.endswith(".jpg")):
                raise RuntimeError("Huggingface returned invalid image path")

            from pathlib import Path
            from PIL import Image
            filename = Path(image_path).name
            actual_path = self.settings.output_dir / filename
            
            if actual_path.exists():
                style_preset = self.style_service.get_style(style)
                def process_image():
                    with Image.open(actual_path) as img:
                        processed = self.postprocessor.finalize(img, style_preset, enhance_image=True)
                        if thumbnail_text:
                            processed = self.overlay_service.apply(processed, thumbnail_text, style_preset)
                        processed.save(actual_path, "JPEG", quality=self.settings.jpeg_quality)

                await asyncio.to_thread(process_image)

            return image_path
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

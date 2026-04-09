"""
Gemini Imagen image generation service.

Uses Google's Imagen 3 model (imagen-3.0-generate-002) via the
Gemini REST API to produce high-quality YouTube thumbnails.

Falls back gracefully when:
  - GEMINI_API_KEY is missing
  - The model is over quota
  - The response is malformed
"""

import asyncio
import base64
import logging
from io import BytesIO

import httpx
from PIL import Image, ImageOps

from app.config import Settings
from app.utils.file_utils import build_output_filename, ensure_directory

logger = logging.getLogger(__name__)

# Models that support image output via Gemini REST API
_IMAGEN_MODELS = frozenset({
    "imagen-3.0-generate-002",
    "imagen-3.0-fast-generate-001",
})
# Fallback: gemini-2.0-flash-preview-image-generation also returns images
_FLASH_IMAGE_MODEL = "gemini-2.0-flash-preview-image-generation"


class GeminiImageService:
    """Generate YouTube thumbnails using Google Imagen / Gemini image models."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.output_dir = ensure_directory(settings.output_dir)

    # ── Public API ─────────────────────────────────────────────────────────────

    async def generate_thumbnail(
        self,
        prompt: str,
        style: str = "social",
        index: int = 1,
        sketch_b64: str | None = None,
    ) -> str:
        """
        Generate a single thumbnail image using Gemini / Imagen.

        Args:
            prompt: Detailed Stable-Diffusion-style image description.
            style: Style preset name (used in filename only).
            index: Variation number (1–3).
            sketch_b64: Optional base64 reference image for composition guidance.

        Returns:
            Relative URL path to the saved JPEG thumbnail.

        Raises:
            RuntimeError: If the API key is missing or all attempts fail.
        """
        if not self.settings.gemini_api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not configured. "
                "Set it in your .env file to use Gemini image generation."
            )

        async with httpx.AsyncClient(timeout=self.settings.request_timeout_seconds) as client:
            image_bytes = await self._generate_imagen(client, prompt, sketch_b64)

        filename = build_output_filename(prompt, style, index, suffix=".jpg")
        output_path = self.output_dir / filename
        await asyncio.to_thread(self._save_jpg, image_bytes, output_path)
        return f"{self.settings.outputs_mount_url}/{output_path.name}"

    # ── Private helpers ─────────────────────────────────────────────────────────

    async def _generate_imagen(
        self,
        client: httpx.AsyncClient,
        prompt: str,
        sketch_b64: str | None,
    ) -> bytes:
        """
        Try Imagen 3 first; fall back to Gemini Flash image generation.
        Both use the same key but different REST shapes.
        """
        model = self.settings.gemini_image_model

        if model in _IMAGEN_MODELS:
            try:
                return await self._call_imagen_api(client, model, prompt)
            except Exception as exc:
                logger.warning(
                    "Imagen model '%s' failed (%s); retrying with flash image model.", model, exc
                )

        # Fallback: Gemini 2.0 Flash multimodal generation
        return await self._call_flash_image_api(client, _FLASH_IMAGE_MODEL, prompt, sketch_b64)

    async def _call_imagen_api(
        self,
        client: httpx.AsyncClient,
        model: str,
        prompt: str,
    ) -> bytes:
        """
        Call the Imagen 3 REST endpoint.
        Endpoint: POST /v1beta/models/{model}:predict
        """
        url = (
            f"{self.settings.gemini_base_url}/models/{model}:predict"
            f"?key={self.settings.gemini_api_key}"
        )
        payload = {
            "instances": [
                {
                    "prompt": self._enrich_prompt(prompt),
                }
            ],
            "parameters": {
                "sampleCount": 1,
                "aspectRatio": "16:9",
                "safetyFilterLevel": "block_few",
                "personGeneration": "allow_adult",
            },
        }

        response = await client.post(url, json=payload)
        if response.status_code == 429:
            raise RuntimeError("Imagen API rate limit exceeded.")
        response.raise_for_status()

        data = response.json()
        return self._extract_image_bytes(data, source="imagen")

    async def _call_flash_image_api(
        self,
        client: httpx.AsyncClient,
        model: str,
        prompt: str,
        sketch_b64: str | None,
    ) -> bytes:
        """
        Call Gemini 2.0 Flash with IMAGE response modality.
        Endpoint: POST /v1beta/models/{model}:generateContent
        """
        url = (
            f"{self.settings.gemini_base_url}/models/{model}:generateContent"
            f"?key={self.settings.gemini_api_key}"
        )

        parts: list[dict] = [{"text": self._enrich_prompt(prompt)}]

        # Attach sketch as image part if provided
        if sketch_b64:
            parts.append(
                {
                    "inline_data": {
                        "mime_type": "image/jpeg",
                        "data": sketch_b64,
                    }
                }
            )

        payload = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]},
        }

        response = await client.post(url, json=payload)
        if response.status_code == 429:
            raise RuntimeError("Gemini Flash image API rate limit exceeded.")
        response.raise_for_status()

        data = response.json()
        return self._extract_image_bytes(data, source="flash")

    def _extract_image_bytes(self, data: dict, source: str) -> bytes:
        """Parse base64 image bytes from either Imagen or Flash response."""
        if source == "imagen":
            try:
                b64 = data["predictions"][0]["bytesBase64Encoded"]
                return base64.b64decode(b64)
            except (KeyError, IndexError, TypeError) as exc:
                raise RuntimeError(f"Unexpected Imagen response format: {data}") from exc
        else:
            # Flash: candidates[0].content.parts[].inlineData.data
            try:
                candidates = data.get("candidates", [])
                for candidate in candidates:
                    parts = candidate.get("content", {}).get("parts", [])
                    for part in parts:
                        inline = part.get("inlineData")
                        if inline and inline.get("mimeType", "").startswith("image/"):
                            return base64.b64decode(inline["data"])
            except Exception:
                pass
            raise RuntimeError(
                f"Gemini Flash image response contained no image data. "
                f"Received: {str(data)[:300]}"
            )

    def _enrich_prompt(self, prompt: str) -> str:
        """Append Imagen-optimized quality tokens to the prompt."""
        quality_suffix = (
            ", professional YouTube thumbnail, ultra-detailed, cinematic lighting, "
            "vibrant colors, high contrast, 4K resolution, sharp focus, depth of field, "
            "photorealistic human face, dramatic shadows, rim light"
        )
        if quality_suffix.strip(",").strip() in prompt:
            return prompt
        return f"{prompt}{quality_suffix}"

    def _save_jpg(self, image_bytes: bytes, output_path) -> None:
        with Image.open(BytesIO(image_bytes)) as img:
            rgb = img.convert("RGB")
            fitted = ImageOps.fit(
                rgb,
                (self.settings.target_width, self.settings.target_height),
                method=Image.Resampling.LANCZOS,
            )
            fitted.save(
                output_path,
                format="JPEG",
                quality=self.settings.jpeg_quality,
                optimize=True,
            )
        logger.info("Gemini image saved → %s", output_path.name)

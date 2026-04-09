import asyncio
import logging
from io import BytesIO
from time import perf_counter

import httpx
from PIL import Image, ImageOps

from app.config import Settings
from app.utils.file_utils import build_output_filename, ensure_directory

logger = logging.getLogger(__name__)


class HuggingFaceThumbnailService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.output_dir = ensure_directory(settings.output_dir)

    async def generate_thumbnail(
        self,
        prompt: str,
        style: str = "social",
        index: int = 1,
        client: httpx.AsyncClient | None = None,
    ) -> str:
        if not self.settings.hf_token:
            raise RuntimeError("Missing HF_TOKEN or HF_API_TOKEN.")

        own_client = client is None
        async_client = client or httpx.AsyncClient(timeout=self.settings.request_timeout_seconds)

        try:
            image_bytes = await self._request_image(async_client, prompt)
            output_path = self.output_dir / build_output_filename(prompt, style, index, suffix=".jpg")
            await asyncio.to_thread(self._save_jpg, image_bytes, output_path)
            return f"{self.settings.outputs_mount_url}/{output_path.name}"
        finally:
            if own_client:
                await async_client.aclose()

    async def _request_image(self, client: httpx.AsyncClient, prompt: str) -> bytes:
        unsupported_models = {"stabilityai/sdxl-turbo"}
        if self.settings.hf_model in unsupported_models:
            raise RuntimeError(
                "HF_MODEL is set to stabilityai/sdxl-turbo, which is no longer available on the current Hugging Face inference endpoint."
            )
        headers = {
            "Authorization": f"Bearer {self.settings.hf_token}",
            "Content-Type": "application/json",
        }
        payload = {
            "inputs": prompt,
            "parameters": {
                "negative_prompt": (
                    "blurry, abstract shapes, circles, plain background, low quality, "
                    "watermark, bad anatomy, duplicate objects, noise, distortion"
                ),
                "width": self.settings.target_width,
                "height": self.settings.target_height,
            },
            "options": {
                "wait_for_model": True,
                "use_cache": False,
            },
        }

        started = perf_counter()
        response = await client.post(
            f"{self.settings.hf_base_url}/{self.settings.hf_model}",
            headers=headers,
            json=payload,
        )
        if response.status_code == 403:
            raise RuntimeError(
                "The Hugging Face token does not have permission to call the configured image inference endpoint."
            )
        if response.status_code == 410:
            raise RuntimeError(
                "The configured Hugging Face model is not available on the current inference endpoint."
            )
        response.raise_for_status()
        elapsed = perf_counter() - started
        logger.info("Hugging Face generation completed in %.2fs", elapsed)
        return response.content

    def _save_jpg(self, image_bytes: bytes, output_path) -> None:
        with Image.open(BytesIO(image_bytes)) as image:
            rgb = image.convert("RGB")
            fitted = ImageOps.fit(rgb, (self.settings.target_width, self.settings.target_height))
            fitted.save(output_path, format="JPEG", quality=self.settings.jpeg_quality, optimize=True)

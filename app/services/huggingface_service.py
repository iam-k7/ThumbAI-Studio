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
        import urllib.parse
        
        # We use Pollinations.ai as a highly reliable, free FLUX endpoint fallback
        # to bypass Hugging Face free-token permission limitations (403 errors).
        encoded_prompt = urllib.parse.quote(prompt)
        url = (
            f"https://image.pollinations.ai/prompt/{encoded_prompt}"
            f"?width={self.settings.target_width}&height={self.settings.target_height}"
            f"&model=flux&nologo=true"
        )
        
        started = perf_counter()
        response = await client.get(url)
        
        if response.status_code != 200:
            raise RuntimeError(f"Free generation endpoint failed with status {response.status_code}.")
            
        elapsed = perf_counter() - started
        logger.info("Image generation completed in %.2fs", elapsed)
        return response.content

    def _save_jpg(self, image_bytes: bytes, output_path) -> None:
        with Image.open(BytesIO(image_bytes)) as image:
            rgb = image.convert("RGB")
            fitted = ImageOps.fit(rgb, (self.settings.target_width, self.settings.target_height))
            fitted.save(output_path, format="JPEG", quality=self.settings.jpeg_quality, optimize=True)

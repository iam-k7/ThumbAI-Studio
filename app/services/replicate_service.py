import asyncio
import logging
from io import BytesIO
from time import perf_counter

import httpx
from PIL import Image, ImageOps

from app.config import Settings
from app.utils.file_utils import build_output_filename, ensure_directory

logger = logging.getLogger(__name__)


class ReplicateThumbnailService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.output_dir = ensure_directory(settings.output_dir)
        self._version_id: str | None = None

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
            for attempt in range(3):
                try:
                    image_url = await self._request_prediction(async_client, prompt)
                    if image_url:
                        output_path = await self._download_and_save(async_client, image_url, prompt, style, index)
                        return f"{self.settings.outputs_mount_url}/{output_path.name}"
                    logger.warning("Replicate returned no image for prompt attempt %s", attempt + 1)
                except RuntimeError as exc:
                    if "rate limit" in str(exc).lower() and attempt < 2:
                        wait_seconds = 3 * (attempt + 1)
                        logger.warning("Replicate rate-limited request; retrying in %ss", wait_seconds)
                        await asyncio.sleep(wait_seconds)
                        continue
                    raise

            raise RuntimeError("Replicate did not return an image after retrying once.")
        finally:
            if own_client:
                await async_client.aclose()

    async def _request_prediction(self, client: httpx.AsyncClient, prompt: str) -> str | None:
        if not self.settings.replicate_api_token:
            raise RuntimeError("Missing REPLICATE_API_TOKEN. Add it to your environment before generating thumbnails.")

        headers = {
            "Authorization": f"Bearer {self.settings.replicate_api_token}",
            "Content-Type": "application/json",
            "Prefer": "wait=60",
        }
        version_id = await self._get_latest_version_id(client, headers)
        payload = {
            "version": version_id,
            "input": {
                "prompt": prompt,
                "negative_prompt": "blurry, low quality, abstract shapes, circles, empty background, watermark, bad anatomy, duplicate objects, distorted face",
                "width": self.settings.target_width,
                "height": self.settings.target_height,
                "num_outputs": 1,
                "apply_watermark": False,
            },
        }

        started = perf_counter()
        response = await client.post(
            f"{self.settings.replicate_base_url}/predictions",
            headers=headers,
            json=payload,
        )
        if response.status_code == 429:
            raise RuntimeError("Replicate rate limit reached. Please retry in a moment.")
        response.raise_for_status()
        prediction = response.json()
        prediction = await self._wait_for_completion(client, headers, prediction)
        elapsed = perf_counter() - started
        logger.info("Replicate prediction completed in %.2fs with status %s", elapsed, prediction.get("status"))

        output = prediction.get("output")
        if isinstance(output, list):
            return next((item for item in output if isinstance(item, str) and item), None)
        if isinstance(output, str):
            return output
        return None

    def _split_model_slug(self, slug: str) -> tuple[str, str]:
        parts = slug.split("/", 1)
        if len(parts) != 2 or not all(parts):
            raise RuntimeError("REPLICATE_MODEL must be in 'owner/name' format.")
        return parts[0], parts[1]

    async def _get_latest_version_id(self, client: httpx.AsyncClient, headers: dict[str, str]) -> str:
        if self._version_id:
            return self._version_id

        owner, name = self._split_model_slug(self.settings.replicate_model)
        response = await client.get(
            f"{self.settings.replicate_base_url}/models/{owner}/{name}",
            headers=headers,
        )
        response.raise_for_status()
        payload = response.json()
        version_id = payload.get("latest_version", {}).get("id")
        if not version_id:
            raise RuntimeError("Replicate model metadata did not include a latest version id.")
        self._version_id = version_id
        return version_id

    async def _wait_for_completion(
        self,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        prediction: dict,
    ) -> dict:
        status = str(prediction.get("status", "")).lower()
        if status in {"succeeded", "failed", "canceled"}:
            return prediction

        poll_url = prediction.get("urls", {}).get("get")
        if not poll_url:
            return prediction

        deadline = perf_counter() + self.settings.request_timeout_seconds
        while perf_counter() < deadline:
            await asyncio.sleep(self.settings.poll_interval_seconds)
            response = await client.get(poll_url, headers=headers)
            response.raise_for_status()
            prediction = response.json()
            status = str(prediction.get("status", "")).lower()
            if status in {"succeeded", "failed", "canceled"}:
                return prediction

        raise RuntimeError("Replicate prediction timed out before completion.")

    async def _download_and_save(
        self,
        client: httpx.AsyncClient,
        image_url: str,
        prompt: str,
        style: str,
        index: int,
    ):
        response = await client.get(image_url)
        response.raise_for_status()
        filename = build_output_filename(prompt, style, index, suffix=".jpg")
        output_path = self.output_dir / filename
        await asyncio.to_thread(self._save_jpg, response.content, output_path)
        return output_path

    def _save_jpg(self, image_bytes: bytes, output_path) -> None:
        with Image.open(BytesIO(image_bytes)) as image:
            rgb = image.convert("RGB")
            fitted = ImageOps.fit(rgb, (self.settings.target_width, self.settings.target_height))
            fitted.save(output_path, format="JPEG", quality=self.settings.jpeg_quality, optimize=True)

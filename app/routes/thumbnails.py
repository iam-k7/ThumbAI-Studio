"""
Thumbnail API routes.

Endpoints:
  GET  /health                     — liveness check
  POST /generate-thumbnail         — JSON body generation (text prompt only)
  POST /generate-thumbnail/upload  — multipart/form-data with optional sketch file
"""

import base64
import logging
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.schemas.thumbnail import GenerateThumbnailRequest, GenerateThumbnailResponse
from app.services.thumbnail_service import ThumbnailStudioService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["thumbnails"])

# Max upload size: 8 MB
_MAX_UPLOAD_BYTES = 8 * 1024 * 1024


@lru_cache
def get_thumbnail_service() -> ThumbnailStudioService:
    return ThumbnailStudioService(get_settings())


# ── Health check ────────────────────────────────────────────────────────────────

@router.get("/health", summary="Liveness check")
async def healthcheck() -> dict[str, str]:
    return {"status": "ok", "service": "ThumbAI Studio"}


# ── JSON generation endpoint ────────────────────────────────────────────────────

@router.post(
    "/generate-thumbnail",
    response_model=GenerateThumbnailResponse,
    summary="Generate thumbnails from a text prompt (JSON body)",
)
async def generate_thumbnail(
    request: GenerateThumbnailRequest,
    service: ThumbnailStudioService = Depends(get_thumbnail_service),
) -> GenerateThumbnailResponse:
    """
    Generate 3 diverse thumbnail variations from a text prompt.

    - Selects an image provider (Gemini / HuggingFace / Replicate)
    - Returns relative paths served via `/outputs/thumbnails/`
    """
    try:
        return await service.generate_thumbnail_set(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


# ── Multipart upload endpoint ───────────────────────────────────────────────────

@router.post(
    "/generate-thumbnail/upload",
    response_model=GenerateThumbnailResponse,
    summary="Generate thumbnails with an optional sketch/photo reference (multipart)",
)
async def generate_thumbnail_with_sketch(
    prompt: Annotated[str, Form(min_length=5, max_length=600)],
    style: Annotated[str, Form()] = "social",
    provider: Annotated[str, Form()] = "auto",
    thumbnail_text: Annotated[str | None, Form()] = None,
    sketch_image: Annotated[UploadFile | None, File()] = None,
    service: ThumbnailStudioService = Depends(get_thumbnail_service),
) -> GenerateThumbnailResponse:
    """
    Generate thumbnails with an optional sketch or reference photo.

    The sketch is encoded as base64 and passed to the Gemini prompt optimizer
    and (where supported) to the image generation provider as a composition guide.

    **Form fields**:
    - `prompt` — describe the thumbnail idea
    - `style` — visual style preset (gaming / tech / fitness / social / kids / business / finance)
    - `provider` — image provider (auto / gemini / huggingface / replicate)
    - `thumbnail_text` — optional bold text to overlay (e.g. "SECRET TRICK REVEALED")
    - `sketch_image` — optional PNG/JPEG sketch or reference photo (max 8 MB)
    """
    sketch_b64: str | None = None

    if sketch_image is not None:
        content_type = sketch_image.content_type or ""
        if not content_type.startswith("image/"):
            raise HTTPException(
                status_code=400,
                detail=f"Uploaded file must be an image (received: {content_type}).",
            )

        raw_bytes = await sketch_image.read()
        if len(raw_bytes) > _MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Sketch image is too large. Maximum size is {_MAX_UPLOAD_BYTES // 1024 // 1024} MB.",
            )
        if not raw_bytes:
            raise HTTPException(status_code=400, detail="Uploaded sketch image is empty.")

        sketch_b64 = base64.b64encode(raw_bytes).decode("utf-8")
        logger.info(
            "Sketch uploaded: %s (%d KB)", sketch_image.filename, len(raw_bytes) // 1024
        )

    request = GenerateThumbnailRequest(
        prompt=prompt,
        style=style,
        provider=provider,  # type: ignore[arg-type]
        sketch_b64=sketch_b64,
        thumbnail_text=thumbnail_text,
    )

    try:
        return await service.generate_thumbnail_set(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

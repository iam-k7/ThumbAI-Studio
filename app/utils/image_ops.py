import io
from typing import Iterable

import numpy as np
from PIL import Image, ImageFilter, ImageOps


def load_image_from_bytes(image_bytes: bytes) -> Image.Image:
    try:
        return Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as exc:  # pragma: no cover
        raise ValueError("Uploaded file is not a valid image.") from exc


def ensure_rgb(image: Image.Image) -> Image.Image:
    if image.mode != "RGB":
        return image.convert("RGB")
    return image


def fit_to_size(image: Image.Image, width: int, height: int) -> Image.Image:
    return ImageOps.fit(ensure_rgb(image), (width, height), method=Image.Resampling.LANCZOS)


def prepare_control_image(image: Image.Image, width: int, height: int) -> Image.Image:
    fitted = fit_to_size(image, width, height)
    image_array = np.array(fitted)

    try:
        import cv2

        edges = cv2.Canny(image_array, 100, 200)
        edges = np.repeat(edges[:, :, None], 3, axis=2)
        return Image.fromarray(edges)
    except Exception:
        fallback = fitted.filter(ImageFilter.FIND_EDGES).convert("RGB")
        return ImageOps.autocontrast(fallback)


def image_to_jpeg_bytes(image: Image.Image, quality: int = 92) -> bytes:
    buffer = io.BytesIO()
    ensure_rgb(image).save(buffer, format="JPEG", quality=quality, optimize=True)
    return buffer.getvalue()


def average_rgb(colors: Iterable[tuple[int, int, int]]) -> tuple[int, int, int]:
    color_list = list(colors)
    if not color_list:
        return (255, 255, 255)

    red = sum(color[0] for color in color_list) // len(color_list)
    green = sum(color[1] for color in color_list) // len(color_list)
    blue = sum(color[2] for color in color_list) // len(color_list)
    return (red, green, blue)

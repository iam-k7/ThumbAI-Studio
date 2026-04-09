from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.config import Settings
from app.services.style_service import StylePreset


class TextOverlayService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._font_candidates = [
            Path("C:/Windows/Fonts/impact.ttf"),
            Path("C:/Windows/Fonts/arialbd.ttf"),
            Path("DejaVuSans-Bold.ttf"),
        ]

    def apply(self, image: Image.Image, text: str | None, style_preset: StylePreset) -> Image.Image:
        if not text:
            return image

        normalized = self._normalize_text(text)
        canvas = image.convert("RGBA")
        draw = ImageDraw.Draw(canvas)
        max_width = int(canvas.width * 0.52)
        max_height = int(canvas.height * 0.28)
        font, lines, _, block_height = self._fit_text(draw, normalized, max_width, max_height)

        if style_preset.overlay_position == "top_left":
            x = int(canvas.width * 0.06)
            y = int(canvas.height * 0.07)
        else:
            x = int(canvas.width * 0.06)
            y = int(canvas.height * 0.67) - block_height

        self._draw_accent(draw, x, y, block_height, style_preset.accent_color)

        cursor_y = y
        for line in lines:
            draw.text(
                (x + 28, cursor_y + 7),
                line,
                font=font,
                fill=(0, 0, 0, 180),
            )
            draw.text(
                (x + 22, cursor_y),
                line,
                font=font,
                fill=(255, 255, 255, 255),
                stroke_width=6,
                stroke_fill=(0, 0, 0, 220),
            )
            bbox = draw.textbbox((0, 0), line, font=font, stroke_width=6)
            cursor_y += (bbox[3] - bbox[1]) + 10

        return canvas.convert("RGB")

    def _normalize_text(self, text: str) -> str:
        trimmed = " ".join(text.strip().split())
        if len(trimmed) <= 20:
            return trimmed.upper()
        return trimmed.title()

    def _draw_accent(
        self,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        block_height: int,
        color: tuple[int, int, int],
    ) -> None:
        draw.rounded_rectangle((x, y, x + 14, y + block_height), radius=10, fill=(*color, 255))

    def _fit_text(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        max_width: int,
        max_height: int,
    ):
        for size in range(104, 43, -4):
            font = self._load_font(size)
            lines = self._wrap_text(draw, text, font, max_width)
            bbox = draw.multiline_textbbox((0, 0), "\n".join(lines), font=font, spacing=10, stroke_width=6)
            width = bbox[2] - bbox[0]
            height = bbox[3] - bbox[1]
            if width <= max_width and height <= max_height:
                return font, lines, width, height

        fallback_font = self._load_font(44)
        lines = self._wrap_text(draw, text, fallback_font, max_width)
        bbox = draw.multiline_textbbox((0, 0), "\n".join(lines), font=fallback_font, spacing=10, stroke_width=6)
        return fallback_font, lines, bbox[2] - bbox[0], bbox[3] - bbox[1]

    def _wrap_text(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        font: ImageFont.ImageFont,
        max_width: int,
    ) -> list[str]:
        words = text.split()
        lines: list[str] = []
        current: list[str] = []

        for word in words:
            trial = " ".join(current + [word])
            bbox = draw.textbbox((0, 0), trial, font=font, stroke_width=6)
            width = bbox[2] - bbox[0]
            if current and width > max_width:
                lines.append(" ".join(current))
                current = [word]
            else:
                current.append(word)

        if current:
            lines.append(" ".join(current))

        return lines[:3]

    def _load_font(self, size: int):
        for candidate in self._font_candidates:
            try:
                return ImageFont.truetype(str(candidate), size)
            except OSError:
                continue
        return ImageFont.load_default()

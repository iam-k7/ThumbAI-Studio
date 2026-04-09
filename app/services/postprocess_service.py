from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from app.config import Settings
from app.services.style_service import StylePreset
from app.utils.image_ops import fit_to_size


class PostProcessingService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def finalize(self, image: Image.Image, style_preset: StylePreset, enhance_image: bool = True) -> Image.Image:
        working = fit_to_size(image, self.settings.target_width, self.settings.target_height)

        if enhance_image:
            working = ImageEnhance.Contrast(working).enhance(1.18)
            working = ImageEnhance.Brightness(working).enhance(1.05)
            working = ImageEnhance.Sharpness(working).enhance(1.18)

        return self._create_text_safe_area(working, style_preset)

    def _create_text_safe_area(self, image: Image.Image, style_preset: StylePreset) -> Image.Image:
        base = image.convert("RGBA")
        width, height = base.size

        if style_preset.overlay_position == "top_left":
            blur_region = (0, 0, int(width * 0.58), int(height * 0.38))
        else:
            blur_region = (0, int(height * 0.52), int(width * 0.62), height)

        region = base.crop(blur_region).filter(ImageFilter.GaussianBlur(radius=9))
        base.paste(region, blur_region)

        overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        if style_preset.gradient_bias == "top":
            for row in range(int(height * 0.45)):
                alpha = int(155 * (1 - row / max(int(height * 0.45), 1)))
                draw.line((0, row, width, row), fill=(0, 0, 0, alpha))
        elif style_preset.gradient_bias == "bottom":
            start = int(height * 0.42)
            for row in range(start, height):
                progress = (row - start) / max(height - start, 1)
                alpha = int(150 * progress)
                draw.line((0, row, width, row), fill=(0, 0, 0, alpha))
        else:
            for column in range(int(width * 0.55)):
                alpha = int(160 * (1 - column / max(int(width * 0.55), 1)))
                draw.line((column, 0, column, height), fill=(0, 0, 0, alpha))

        return Image.alpha_composite(base, overlay).convert("RGB")

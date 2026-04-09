from pathlib import Path

from PIL import Image

from app.config import Settings
from app.services.postprocess_service import PostProcessingService
from app.services.style_service import StyleService


def test_finalize_resizes_to_target_dimensions(tmp_path: Path):
    settings = Settings(output_dir=tmp_path / "thumbs")
    service = PostProcessingService(settings)
    style = StyleService().get_style("social")
    image = Image.new("RGB", (900, 900), (120, 160, 200))

    result = service.finalize(image, style, enhance_image=True)

    assert result.size == (settings.target_width, settings.target_height)
    assert result.mode == "RGB"

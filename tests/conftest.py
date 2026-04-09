import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.main import app
from app.routes.thumbnails import get_thumbnail_service
from app.schemas.thumbnail import GenerateThumbnailResponse


class FakeThumbnailService:
    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    async def generate_thumbnail_set(self, request) -> GenerateThumbnailResponse:
        image_paths: list[str] = []
        for index in range(1, 4):
            image_path = self.output_dir / f"fake-thumbnail-{index}.jpg"
            Image.new("RGB", (1024, 576), (18 * index, 32, 54)).save(image_path, format="JPEG")
            image_paths.append(f"/outputs/thumbnails/{image_path.name}")
        return GenerateThumbnailResponse(images=image_paths)


@pytest.fixture
def client(tmp_path: Path):
    fake_service = FakeThumbnailService(tmp_path / "outputs")
    app.dependency_overrides[get_thumbnail_service] = lambda: fake_service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

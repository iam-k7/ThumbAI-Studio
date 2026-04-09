import re
from datetime import datetime
from pathlib import Path


def slugify(value: str, fallback: str = "thumbnail") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return cleaned[:60] or fallback


def build_output_filename(prompt: str, style: str, index: int, suffix: str = ".jpg") -> str:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    prompt_slug = slugify(prompt)
    style_slug = slugify(style, fallback="style")
    return f"{timestamp}-{style_slug}-{prompt_slug}-{index}{suffix}"


def ensure_directory(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path

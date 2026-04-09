import pytest

from app.config import Settings
from app.services.gemini_service import GeminiPromptService
from app.services.style_service import StyleService


class _FakeResponse:
    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": """```json
{"prompts":["High quality YouTube thumbnail of shocked gamer close-up, left-side subject composition, strong facial expression with shock, expressive human face, gaming arena background, high contrast, 4k","High quality YouTube thumbnail of reacting gamer half-body, right-side subject composition, excitement, expressive human face, dynamic gaming background, high contrast, 4k","High quality YouTube thumbnail of gamer in battle arena, wide cinematic scene, curiosity, expressive human face, storytelling environment, high contrast, 4k"]}
```"""
                            }
                        ]
                    }
                }
            ]
        }


class _FakeAsyncClient:
    def __init__(self, *args, **kwargs) -> None:
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def post(self, *args, **kwargs):
        return _FakeResponse()


@pytest.mark.anyio
async def test_generate_prompts_parses_three_prompts_from_gemini(monkeypatch):
    settings = Settings.model_validate({"GEMINI_API_KEY": "test-key"})
    style_service = StyleService()
    service = GeminiPromptService(settings, style_service)
    preset = style_service.get_style("gaming")

    monkeypatch.setattr("app.services.gemini_service.httpx.AsyncClient", _FakeAsyncClient)

    result = await service.generate_prompts("secret boss fight reveal", preset)

    assert result.provider == "gemini"
    assert len(result.prompts) == 3
    assert "left-side subject composition" in result.prompts[0]


@pytest.mark.anyio
async def test_generate_prompts_falls_back_without_key():
    settings = Settings.model_validate({})
    style_service = StyleService()
    service = GeminiPromptService(settings, style_service)
    preset = style_service.get_style("social")

    result = await service.generate_prompts("viral reaction reveal", preset)

    assert result.provider == "fallback"
    assert len(result.prompts) == 3

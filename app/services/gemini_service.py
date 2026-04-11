"""
GeminiPromptService — text-to-prompt optimizer.

Uses Gemini Flash to turn a raw user idea into 3 DIVERSE, content-aware
Stable-Diffusion-style prompts, each with a unique composition angle:
  1. Close-up face / LEFT composition
  2. Half-body action / RIGHT composition
  3. Wide cinematic scene / OFF-CENTER composition

The system prompt is crafted to prevent repeated designs across variations
and adapts the visual style to the user's content category (not just preset).
"""

import json
import logging
import re
from dataclasses import dataclass, field

import httpx

from app.config import Settings
from app.services.style_service import StylePreset, StyleService

logger = logging.getLogger(__name__)


@dataclass
class PromptGenerationResult:
    prompts: list[str]
    provider: str
    warnings: list[str] = field(default_factory=list)


class GeminiPromptService:
    """Optimize raw user prompts into 3 diverse AI image prompts via Gemini."""

    def __init__(self, settings: Settings, style_service: StyleService) -> None:
        self.settings = settings
        self.style_service = style_service

    # ── Public API ──────────────────────────────────────────────────────────────

    async def generate_prompts(
        self,
        user_prompt: str,
        style_preset: StylePreset,
        sketch_b64: str | None = None,
    ) -> PromptGenerationResult:
        """
        Generate 3 diverse, content-aware image prompts for the given topic.

        Falls back to deterministic StyleService prompts when Gemini is
        unavailable or returns an invalid response.
        """
        fallback_prompts = self.style_service.build_prompt_variations(
            user_prompt, style_preset, image_context=None
        )

        if not self.settings.gemini_api_key:
            return PromptGenerationResult(
                prompts=fallback_prompts,
                provider="fallback",
                warnings=["GEMINI_API_KEY is missing — using deterministic prompt variations."],
            )

        has_sketch = bool(sketch_b64)
        payload = self._build_payload(user_prompt, style_preset, has_sketch)

        try:
            async with httpx.AsyncClient(timeout=self.settings.request_timeout_seconds) as client:
                response = await client.post(
                    f"{self.settings.gemini_base_url}/models/{self.settings.gemini_model}:generateContent",
                    params={"key": self.settings.gemini_api_key},
                    json=payload,
                )
                response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("Gemini prompt API unavailable: %s", exc)
            return PromptGenerationResult(
                prompts=fallback_prompts,
                provider="fallback",
                warnings=["Gemini was unreachable — using deterministic prompt variations."],
            )

        parsed = self._parse_response(response.json())
        prompts = self._normalize_prompts(parsed.get("prompts"))

        if len(prompts) == 3:
            # QC: repair any weak prompt with a deterministic fallback
            qc_fallback = self.style_service.build_prompt_variations(
                user_prompt, style_preset, image_context=None
            )
            repaired = [
                p if self._looks_valid(p) else qc_fallback[i]
                for i, p in enumerate(prompts)
            ]
            return PromptGenerationResult(prompts=repaired, provider="gemini")

        logger.warning("Gemini returned %d prompts instead of 3 — using fallback.", len(prompts))
        return PromptGenerationResult(
            prompts=fallback_prompts,
            provider="fallback",
            warnings=["Gemini returned an invalid prompt count — using deterministic variations."],
        )

    # ── Private helpers ─────────────────────────────────────────────────────────

    def _build_payload(
        self,
        user_prompt: str,
        style_preset: StylePreset,
        has_sketch: bool,
    ) -> dict:
        return {
            "contents": [
                {
                    "parts": [
                        {"text": self._build_system_prompt(user_prompt, style_preset, has_sketch)}
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.7,          # higher creativity for diverse outputs
                "topP": 0.9,
                "responseMimeType": "application/json",
            },
        }

    def _build_system_prompt(
        self,
        user_prompt: str,
        style_preset: StylePreset,
        has_sketch: bool,
    ) -> str:
        sketch_note = (
            "\nNote: A reference sketch or photo is attached. Preserve its subject and composition "
            "while enhancing realism."
            if has_sketch
            else ""
        )

        return (
            "You are a professional YouTube thumbnail designer AI.\n\n"
            "Generate 3 HIGH-QUALITY and VISUALLY DIFFERENT thumbnail prompts for image generation.\n\n"
            "INPUT:\n"
            f"User Idea: {user_prompt}\n"
            f"Category: {style_preset.name}\n"
            f"{sketch_note}\n\n"
            "STRICT RULES:\n\n"
            "1. HUMAN SUBJECT (MANDATORY):\n"
            "- Include a man or woman\n"
            "- Face must be expressive (shock, excitement, curiosity)\n"
            "- Close-up or half-body\n"
            "- Eyes sharp and clear\n\n"
            "2. COMPOSITION VARIATION:\n"
            "- Prompt 1: Face on LEFT side\n"
            "- Prompt 2: Face on RIGHT side\n"
            "- Prompt 3: Wide cinematic (off-center)\n"
            "- NEVER generate same layout\n\n"
            "3. BACKGROUND DESIGN:\n"
            "- Must match category:\n"
            "  * Tech -> glowing UI, laptop, futuristic setup\n"
            "  * Gaming -> explosions, neon lighting\n"
            "  * Fitness -> gym, dramatic shadows\n"
            "  * Social -> colorful viral background\n"
            "- Background slightly blurred (depth of field)\n\n"
            "4. LIGHTING:\n"
            "- Cinematic lighting\n"
            "- High contrast\n"
            "- Vibrant colors\n"
            "- Rim lighting (glow edges)\n\n"
            "5. TEXT SPACE:\n"
            "- Leave empty space for bold text\n"
            "- Avoid clutter\n\n"
            "OUTPUT FORMAT:\n"
            'Return ONLY valid JSON in the format: {"prompts": ["...prompt 1...", "...prompt 2...", "...prompt 3..."]}\n\n'
            "PROMPT 1 TEMPLATE:\n"
            f"A close-up of a shocked man on the left side, reacting to {user_prompt}, modern {style_preset.name} background, cinematic lighting, high contrast, vibrant colors, blurred background, professional YouTube thumbnail, ultra detailed, sharp focus, realistic human face\n\n"
            "PROMPT 2 TEMPLATE:\n"
            f"A half-body woman on the right side pointing at {user_prompt}, dynamic {style_preset.name} background, dramatic lighting, strong shadows, high contrast, vibrant colors, depth of field, professional YouTube thumbnail, ultra detailed, sharp focus\n\n"
            "PROMPT 3 TEMPLATE:\n"
            f"A wide cinematic scene with a human reacting to {user_prompt}, environment showing {style_preset.name} context, subject off-center, immersive background, cinematic lighting, high contrast, professional YouTube thumbnail, ultra detailed, 4k\n\n"
            "NEGATIVE PROMPT TO AVOID:\n"
            "blurry, low quality, abstract shapes, circles, empty background, watermark, bad anatomy, distortion\n\n"
            "FAILSAFE:\n"
            "If output lacks human subject or looks generic:\n"
            "- regenerate with stronger emotion\n"
            "- improve lighting\n"
            "- increase subject clarity"
        )

    def _parse_response(self, payload: dict) -> dict:
        try:
            text = payload["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError):
            return {}

        cleaned = text.strip()
        try:
            parsed = json.loads(cleaned)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            pass

        cleaned = re.sub(r"```json|```", "", cleaned, flags=re.IGNORECASE).strip()
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            return {}

        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}

    def _normalize_prompts(self, prompts: object) -> list[str]:
        if not isinstance(prompts, list):
            return []
        normalized: list[str] = []
        for p in prompts:
            if isinstance(p, str):
                cleaned = " ".join(p.split()).strip()
                if cleaned:
                    normalized.append(cleaned)
        return normalized[:3]

    def _looks_valid(self, prompt: str) -> bool:
        lower = prompt.lower()
        has_human = any(w in lower for w in ("human", "man", "woman", "face", "person"))
        has_emotion = any(
            w in lower
            for w in ("shock", "excitement", "anger", "curiosity", "emotion", "expression", "disbelief")
        )
        has_composition = any(
            w in lower
            for w in ("left", "right", "off-center", "close-up", "half-body", "wide", "cinematic")
        )
        return has_human and has_emotion and has_composition

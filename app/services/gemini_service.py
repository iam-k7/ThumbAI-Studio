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
            "A reference sketch or photo is attached. Preserve its subject and composition "
            "while enhancing realism, cinematic lighting, and visual polish."
            if has_sketch
            else "No reference image is provided."
        )

        return (
            "You are an elite YouTube thumbnail art director with a decade of experience "
            "designing viral, click-driving thumbnails for top creators.\n\n"
            "━━━ TASK ━━━\n"
            "Generate EXACTLY 3 image generation prompts — each for a DIFFERENT visual treatment "
            "of the same topic. Each prompt must produce a visually DISTINCT thumbnail, not just "
            "a rephrasing of the others.\n\n"
            "━━━ USER REQUEST ━━━\n"
            f"Topic: {user_prompt}\n"
            f"Style preset: {style_preset.name}\n"
            f"Scene tags: {style_preset.scene_tags}\n"
            f"Background direction: {style_preset.background_hint}\n"
            f"Color strategy: {style_preset.color_strategy}\n"
            f"Reference image: {sketch_note}\n\n"
            "━━━ STRICT COMPOSITION RULES ━━━\n"
            "Prompt 1 — CLOSE-UP FACE (LEFT COMPOSITION):\n"
            "  • Extreme close-up of a human face, positioned on the LEFT third of the frame\n"
            "  • Emotion: shock, disbelief, excitement, or curiosity — eyes wide, eyebrows raised\n"
            "  • Clean, slightly blurred background with strong topic-relevant visual context\n"
            "  • Right side: clear empty space for bold text overlay\n\n"
            "Prompt 2 — HALF-BODY ACTION (RIGHT COMPOSITION):\n"
            "  • Half-body human shot, positioned on the RIGHT third of the frame\n"
            "  • Dynamic action: pointing, reacting, gesturing, presenting, or showing an object\n"
            "  • Topic-relevant props or environment visible in background\n"
            "  • Left side: clean space for bold text overlay\n\n"
            "Prompt 3 — WIDE CINEMATIC SCENE (OFF-CENTER COMPOSITION):\n"
            "  • Wide shot with human slightly off-center (not exactly centered)\n"
            "  • Full environment storytelling — context, scale, and atmosphere\n"
            "  • Dramatic depth: foreground, subject, and background all contribute to the story\n"
            "  • One clean area for bold text without covering the subject\n\n"
            "━━━ CONTENT ADAPTATION RULES ━━━\n"
            "• Adapt the visual elements directly to the topic — do NOT use generic placeholders\n"
            "• If topic is tech/AI: show screens, code, gadgets, holographic UI\n"
            "• If topic is gaming: show game-accurate references, weapons, arena, HUD elements\n"
            "• If topic is finance/business: show charts, money, luxury office, aspirational objects\n"
            "• If topic is fitness: show gym, weights, sweat, dramatic lighting\n"
            "• The human's clothing, props, and setting must match the EXACT topic\n\n"
            "━━━ QUALITY REQUIREMENTS (apply to ALL prompts) ━━━\n"
            "• Always include exactly ONE expressive human (man or woman with clear face)\n"
            "• Cinematic lighting: rim light, dramatic shadows, high contrast\n"
            "• Vibrant, saturated palette using the style's color strategy\n"
            "• Ultra-detailed, sharp focus, depth of field, 4K quality\n"
            f"• NEGATIVE: {self.style_service.negative_prompt}\n\n"
            "━━━ OUTPUT FORMAT ━━━\n"
            'Return ONLY valid JSON: {"prompts": ["...prompt 1...", "...prompt 2...", "...prompt 3..."]}\n'
            "No markdown fences, no explanations, no extra keys."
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

from dataclasses import dataclass


@dataclass(frozen=True)
class StylePreset:
    name: str
    scene_tags: str
    background_hint: str
    color_strategy: str
    overlay_position: str
    accent_color: tuple[int, int, int]
    gradient_bias: str


@dataclass(frozen=True)
class PromptVariation:
    name: str
    composition: str
    text_space: str
    shot_type: str


class StyleService:
    negative_prompt = (
        "blurry, low quality, abstract shapes, circles, empty background, watermark, "
        "bad anatomy, duplicate objects, distorted face"
    )

    _styles: dict[str, StylePreset] = {
        "gaming": StylePreset(
            name="gaming",
            scene_tags="explosions, weapons, action scene, neon lights, intense gaming storytelling",
            background_hint="cinematic gaming arena with battle effects, motion blur, glowing HUD, and controlled chaos",
            color_strategy="neon red and electric blue",
            overlay_position="top_left",
            accent_color=(255, 87, 34),
            gradient_bias="left",
        ),
        "tech": StylePreset(
            name="tech",
            scene_tags="glowing UI, futuristic screens, premium gadgets, high-end innovation",
            background_hint="modern tech lab or studio with holographic UI, luminous screens, and sleek devices",
            color_strategy="blue and purple",
            overlay_position="bottom_left",
            accent_color=(75, 156, 255),
            gradient_bias="bottom",
        ),
        "fitness": StylePreset(
            name="fitness",
            scene_tags="gym lighting, shadows, sweat, muscles, transformation energy",
            background_hint="dramatic gym floor with weights, smoke, sweat particles, and intense training atmosphere",
            color_strategy="black and orange",
            overlay_position="bottom_left",
            accent_color=(255, 108, 24),
            gradient_bias="left",
        ),
        "social": StylePreset(
            name="social",
            scene_tags="viral emotion, creator storytelling, expressive face, curiosity, drama",
            background_hint="energetic creator set with props, dramatic lights, and a story-driven lifestyle environment",
            color_strategy="yellow and red",
            overlay_position="bottom_left",
            accent_color=(255, 214, 10),
            gradient_bias="left",
        ),
        "kids": StylePreset(
            name="kids",
            scene_tags="playful storytelling, joyful reaction, colorful props, animated energy",
            background_hint="bright playful set with colorful objects, cheerful lighting, and kid-friendly storytelling depth",
            color_strategy="cyan and yellow",
            overlay_position="bottom_left",
            accent_color=(74, 214, 241),
            gradient_bias="left",
        ),
        "business": StylePreset(
            name="business",
            scene_tags="money, success visuals, charts, authority, wealth storytelling",
            background_hint="luxury office, charts, city lights, premium finance atmosphere, and aspirational business environment",
            color_strategy="green and gold",
            overlay_position="bottom_left",
            accent_color=(120, 189, 77),
            gradient_bias="bottom",
        ),
        "finance": StylePreset(
            name="finance",
            scene_tags="money, success visuals, charts, authority, wealth storytelling",
            background_hint="luxury office, charts, city lights, premium finance atmosphere, and aspirational business environment",
            color_strategy="green and gold",
            overlay_position="bottom_left",
            accent_color=(120, 189, 77),
            gradient_bias="bottom",
        ),
    }

    _variations: tuple[PromptVariation, ...] = (
        PromptVariation(
            name="left",
            composition="left side composition, subject on the left third, text-safe space on the right",
            text_space="clear empty space on the right for big bold text",
            shot_type="close-up human face, extreme facial expression, eyes sharp and attention-grabbing",
        ),
        PromptVariation(
            name="right",
            composition="right side composition, human on the right third, text-safe space on the left",
            text_space="clear empty space on the left for big bold text",
            shot_type="half-body human with action pose or gesture like pointing, reacting, or presenting",
        ),
        PromptVariation(
            name="wide",
            composition="wide composition, cinematic scene, human slightly off-center, layered storytelling environment",
            text_space="clean bold-text space without clutter",
            shot_type="human plus environment storytelling, dynamic framing, professional thumbnail energy",
        ),
    )

    def list_styles(self) -> list[str]:
        return ["gaming", "tech", "fitness", "kids", "social", "business", "finance"]

    def get_style(self, name: str | None) -> StylePreset:
        normalized = (name or "social").strip().lower()
        if normalized not in self._styles:
            raise ValueError(f"Unsupported style '{name}'. Choose from {', '.join(self.list_styles())}.")
        return self._styles[normalized]

    def build_prompt_variations(
        self,
        user_prompt: str,
        style_preset: StylePreset,
        image_context: str | None = None,
    ) -> list[str]:
        prompts = [
            self._compose_prompt(user_prompt, style_preset, variation, image_context)
            for variation in self._variations
        ]
        return [self._rewrite_if_needed(prompt, user_prompt, style_preset, variation, image_context) for prompt, variation in zip(prompts, self._variations)]

    def _compose_prompt(
        self,
        user_prompt: str,
        style_preset: StylePreset,
        variation: PromptVariation,
        image_context: str | None = None,
    ) -> str:
        human_subject = self._human_subject_guidance(user_prompt)
        reference_hint = (
            f", use this optional image as loose visual context: {image_context}"
            if image_context
            else ""
        )
        return (
            f"High quality YouTube thumbnail of {user_prompt}, {human_subject}, {variation.shot_type}, "
            f"{variation.composition}, {variation.text_space}, strong emotional expression with shock, excitement, curiosity, or anger, "
            f"face large and attention-grabbing, eyes sharp and clear, one clear main subject, topic-matched background design, "
            f"{style_preset.scene_tags}, {style_preset.background_hint}, color strategy {style_preset.color_strategy}, "
            f"background slightly blurred for depth of field, cinematic lighting, rim light, dramatic shadows, vibrant colors, high contrast, "
            f"preserve one clean uncluttered area for bold thumbnail text, avoid clutter, viral top-creator thumbnail style, "
            f"professional YouTube thumbnail, ultra detailed, sharp focus, cinematic lighting, vibrant colors, high contrast, 4k, realistic human face, depth of field{reference_hint}"
        )

    def _rewrite_if_needed(
        self,
        prompt: str,
        user_prompt: str,
        style_preset: StylePreset,
        variation: PromptVariation,
        image_context: str | None,
    ) -> str:
        prompt_lower = prompt.lower()
        has_human = any(marker in prompt_lower for marker in ("human", "man", "woman", "face"))
        has_emotion = any(marker in prompt_lower for marker in ("shock", "excitement", "anger", "curiosity", "expression", "emotion"))
        has_composition = any(
            marker in prompt_lower
            for marker in ("left side", "right side", "off-center", "close-up", "half-body", "wide composition")
        )

        if has_human and has_emotion and has_composition:
            return prompt

        return self._compose_prompt(user_prompt, style_preset, variation, image_context)

    def _human_subject_guidance(self, user_prompt: str) -> str:
        prompt_lower = user_prompt.lower()
        non_human_markers = (
            "no human",
            "no person",
            "without human",
            "without person",
            "logo only",
            "product only",
            "object only",
        )
        if any(marker in prompt_lower for marker in non_human_markers):
            return "main subject based exactly on the requested non-human subject"
        return "always include one expressive human subject, man or woman, face sharp, clear, and attention-grabbing"

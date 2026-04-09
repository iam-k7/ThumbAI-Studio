from app.services.style_service import StyleService


def test_build_prompt_variations_returns_three_unique_layouts():
    service = StyleService()
    preset = service.get_style("tech")

    prompts = service.build_prompt_variations("AI laptop review", preset)

    assert len(prompts) == 3
    assert prompts[0] != prompts[1] != prompts[2]
    assert "left side composition" in prompts[0]
    assert "right side composition" in prompts[1]
    assert "wide composition" in prompts[2]


def test_prompt_variations_include_human_subject_and_style_background():
    service = StyleService()
    preset = service.get_style("gaming")

    prompts = service.build_prompt_variations("secret boss fight reveal", preset)

    assert all("expressive human subject" in prompt for prompt in prompts)
    assert all("gaming arena" in prompt or "gaming" in prompt for prompt in prompts)


def test_non_human_prompt_respects_user_override():
    service = StyleService()
    preset = service.get_style("tech")

    prompts = service.build_prompt_variations("product only futuristic laptop hero shot", preset)

    assert all("non-human subject" in prompt for prompt in prompts)


def test_list_styles_includes_core_ui_styles():
    styles = StyleService().list_styles()
    assert "gaming" in styles
    assert "tech" in styles
    assert "fitness" in styles
    assert "social" in styles

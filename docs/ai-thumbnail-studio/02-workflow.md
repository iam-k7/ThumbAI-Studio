# AI Thumbnail Studio

## Phase 2: Workflow Design

**BMAD Role:** `bmad-workflow-builder`

## End-to-End Workflow

```text
User Input
  -> Prompt Processing
  -> Style Mapping
  -> Prompt Optimization
  -> Image Generation
  -> Post-processing
  -> Text Overlay
  -> Final Output
```

## Step Breakdown

### 1. User Input

The user starts in one of two modes:

- Text-to-thumbnail: enters a prompt, chooses a style, sets variations, and optionally provides headline text
- Image-to-thumbnail: uploads or sketches an image, adds a prompt, chooses a style, and optionally provides headline text

### 2. Prompt Processing

The system sanitizes input, trims unsupported values, validates prompt length, and normalizes optional fields such as overlay text, variation count, and seed. For image-driven requests, the uploaded asset is converted into a controlled image representation suitable for ControlNet guidance.

### 3. Style Mapping

The selected style preset injects visual guidance into the generation plan:

- `gaming`: dramatic lighting, neon contrast, intense composition
- `tech`: sleek lighting, clean product framing, sharp gradients
- `fitness`: energetic action, punchy contrast, confident framing
- `kids`: bright colors, soft shapes, playful composition
- `social`: lifestyle framing, approachable energy, mobile-first readability

If the user enables auto-style detection, the prompt is scanned for domain keywords and mapped to the most probable preset.

### 4. Prompt Optimization

Ollama improves the input prompt into a thumbnail-oriented generation prompt. The optimizer adds:

- focal subject direction
- background cleanliness and blur guidance
- high-contrast visual language
- safe negative space for text
- style-specific art direction

If Ollama is unavailable, the system falls back to a deterministic prompt composer so generation still proceeds locally.

### 5. Image Generation

- Text requests use Stable Diffusion XL for text-to-image generation
- Image or sketch requests use Stable Diffusion XL plus ControlNet to preserve user structure
- The system can generate multiple variations in one pass

### 6. Post-Processing

Each generated image is refined before export:

- fit to the YouTube aspect ratio
- resize to `1280x720`
- apply brightness, contrast, and sharpness enhancement
- carve out readable text space with gradient and blur treatments
- reinforce the "thumbnail first" composition rules

### 7. Text Overlay

If headline text is provided or derived, the overlay engine:

- wraps the copy for large-format readability
- chooses bold placement based on style
- applies outline, shadow, and spacing for small-size legibility
- preserves the subject by using safe margins and overlay zones

### 8. Final Output

The final image is converted to JPG, stored in `/outputs/thumbnails/`, exposed via the API, displayed in the UI, and offered as a direct download.

## Workflow Guarantees

- Subject visibility stays prioritized
- Background remains clean, soft, or visually controlled
- Contrast stays strong enough for YouTube scanability
- Space for text is preserved through prompt and post-processing rules
- Output is always saved as a JPG at `1280x720`

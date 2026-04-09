# AI Thumbnail Studio

## Phase 5: QA Plan

**BMAD Role:** `bmad-agent-qa`

## QA Objectives

- Validate that valid inputs produce exportable thumbnails
- Guarantee JPG-only output at `1280x720`
- Confirm style routing and overlay behavior
- Verify UI interaction paths for prompt and image workflows
- Stress edge cases without breaking local usability

## Test Scope

| Area | Coverage Focus |
| --- | --- |
| API validation | text prompt, image upload, variation bounds, invalid payloads |
| Output validation | JPG format, target resolution, file persistence, metadata correctness |
| Style correctness | preset mapping, auto-style detection, style prompt enrichment |
| UI functionality | prompt flow, image flow, sketch flow fallback, download behavior |
| Post-processing | aspect ratio fitting, enhancement pass, overlay readability |
| Reliability | missing Ollama, missing diffusion models, mock fallback behavior |

## Functional Test Cases

### Text Input

1. Submit a valid prompt with a chosen style and confirm a JPG response is returned.
2. Submit a valid prompt with auto-style detection enabled and confirm a style is selected.
3. Submit an empty prompt and confirm validation rejects the request.
4. Submit a variation count above the configured limit and confirm validation rejects the request.

### Image Input

1. Upload a valid PNG or JPG plus prompt and confirm controlled generation succeeds.
2. Upload a corrupted file and confirm the API returns a clear validation error.
3. Submit an image request without a prompt and confirm the API rejects the request.

### Output Validation

1. Confirm every saved artifact is a JPG.
2. Confirm every saved artifact is exactly `1280x720`.
3. Confirm generated files land in `/outputs/thumbnails/`.
4. Confirm download URLs match the saved file names.

### Style Correctness

1. Confirm `gaming` outputs use dramatic prompt tags and top-weighted overlay placement.
2. Confirm `tech` outputs use cleaner layouts and cooler prompt cues.
3. Confirm auto-style detection maps gaming-heavy prompts to the gaming preset.

### UI Functionality

1. Generate from prompt through the Streamlit form.
2. Upload an image and generate through the image tab.
3. If the drawable canvas component is installed, sketch and generate from the canvas.
4. Download a returned JPG from the UI.

## Edge Cases

- Ollama unavailable: deterministic prompt fallback should activate
- Diffusers unavailable in live mode: app should fail with a clear setup message
- Mock mode enabled: system should still return valid JPG outputs for smoke testing
- Long overlay text: overlay engine should wrap cleanly without clipping
- Extremely tall or square inputs: post-processing should crop safely into `16:9`

## Automation Plan

- Unit tests for style detection, overlay preparation, and image fitting
- API tests for both generation endpoints using a stubbed thumbnail service
- Manual UI smoke test for the Streamlit workflow

## Exit Criteria

- Automated tests pass
- Output contract remains stable
- Manual UI flow works in local mode
- Error states remain understandable for creators using the tool locally

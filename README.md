# AI Thumbnail Studio

AI Thumbnail Studio generates high-quality YouTube thumbnail variations with a multi-provider pipeline:

- Gemini for structured thumbnail prompt generation
- Hugging Face and Replicate for image generation with provider fallback
- FastAPI for the backend API
- Streamlit for the frontend UI

## What It Does

- Generates 3 varied thumbnail compositions for every prompt
- Keeps human emotion, storytelling, and text-safe composition as the design priority
- Saves all generated outputs as JPG files in [`outputs/thumbnails`](/d:/ThumbAI%20Studio/outputs/thumbnails)
- Falls back from Hugging Face to Replicate automatically when `AI_PROVIDER=auto`

## Environment Setup

Create `.env` with the same keys shown in [`.env.example`](/d:/ThumbAI%20Studio/.env.example):

```env
GEMINI_API_KEY=your_key
HF_API_TOKEN=your_token
HF_MODEL=stabilityai/sdxl-turbo
REPLICATE_API_TOKEN=your_token
REPLICATE_MODEL=stability-ai/sdxl
AI_PROVIDER=auto
APP_NAME=AI Thumbnail Studio
OUTPUT_DIR=outputs/thumbnails
MAX_IMAGES=3
TIMEOUT=120
```

## Run

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the backend:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Start the UI in a second terminal:

```bash
streamlit run ui/streamlit_app.py
```

## API

- `POST /generate-thumbnail`
- `GET /health`

Example request:

```json
{
  "prompt": "Shocked gamer finds a secret weapon",
  "style": "gaming"
}
```

Example response:

```json
{
  "images": [
    "/outputs/thumbnails/example-1.jpg",
    "/outputs/thumbnails/example-2.jpg",
    "/outputs/thumbnails/example-3.jpg"
  ]
}
```

## Notes

- `AI_PROVIDER=auto` tries Hugging Face first, then Replicate.
- Gemini is used to generate the three prompt variations. If Gemini is unavailable, the app falls back to deterministic prompt templates.
- All generated images are saved locally as `.jpg`.

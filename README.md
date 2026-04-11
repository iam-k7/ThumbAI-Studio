# AI Thumbnail Studio

AI Thumbnail Studio generates high-quality YouTube thumbnail variations:

- Hugging Face for image generation
- FastAPI for the backend API
- Streamlit for the frontend UI

## What It Does

- Generates 3 varied thumbnail compositions for every prompt
- Keeps human emotion, storytelling, and text-safe composition as the design priority
- Saves all generated outputs as JPG files in `outputs/thumbnails`

## Environment Setup

Create `.env` with the same keys shown in [`.env.example`](/d:/ThumbAI%20Studio/.env.example):

```env
HF_API_TOKEN=your_token
HF_MODEL=black-forest-labs/FLUX.1-schnell   # for image generation
AI_THUMBNAIL_OLLAMA_MODEL=phi3              # for prompt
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

- All generated images are saved locally as `.jpg`.
- The generation API integrates with Hugging Face inference.

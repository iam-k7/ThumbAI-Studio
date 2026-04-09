from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.routes.thumbnails import router as thumbnail_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Local-first AI thumbnail generator for YouTube creators.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/outputs", StaticFiles(directory=str(settings.output_dir.parent)), name="outputs")
app.include_router(thumbnail_router)


@app.get("/")
def root() -> dict[str, str]:
    return {"message": f"{settings.app_name} is running."}

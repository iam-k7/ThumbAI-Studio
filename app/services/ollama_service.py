import httpx
import logging
from app.config import Settings

logger = logging.getLogger(__name__)

class OllamaService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.base_url = "http://127.0.0.1:11434"
        self.model = getattr(self.settings, "ollama_model", "phi3")

    async def extract_thumbnail_text(self, prompt: str) -> str | None:
        """Use local Ollama model to classify and extract intended overlay text from a prompt."""
        system_msg = (
            "You are a strict text extractor API. Given the user's prompt, if they explicitly mention placing or adding text "
            "on the image/thumbnail, output ONLY the exact text they want to add. "
            "Do NOT include any surrounding explanation or quotes. "
            "If they do NOT ask for text to be placed on the thumbnail, output exactly the word NONE. "
            "DO NOT OUTPUT ANYTHING ELSE."
        )
        
        payload = {
            "model": self.model,
            "prompt": f"{system_msg}\n\nUser Prompt: {prompt}\n\nExtracted:",
            "stream": False,
        }
        
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(f"{self.base_url}/api/generate", json=payload)
                response.raise_for_status()
                data = response.json()
                
                text = data.get("response", "").strip()
                if not text or text.upper() == "NONE" or "NONE" in text.upper():
                    return None
                
                # Remove common quotes
                if text.startswith('"') and text.endswith('"'):
                    text = text[1:-1]
                elif text.startswith("'") and text.endswith("'"):
                    text = text[1:-1]
                    
                return text.strip() or None
        except Exception as e:
            logger.warning("Ollama text extraction failed: %s", e)
            return None

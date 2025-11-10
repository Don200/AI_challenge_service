import logging
import os
from typing import Optional

from google import genai
from .interfaces import LLMClient

logger = logging.getLogger(__name__)

# заглушка через gemini
class GeminiLLMClient(LLMClient):
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
    ) -> None:
        resolved_api_key = api_key or os.getenv("GEMINI_API_KEY")

        if not resolved_api_key:
            logger.warning("GEMINI_API_KEY is not set; Gemini client will return empty responses.")
            self.client: Optional[genai.Client] = None
        else:
            self.client = genai.Client(api_key=resolved_api_key)

        self.model = model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    def generate(self, prompt: str) -> str:
        if not self.client:
            return ""

        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt,
            )
        except Exception as exc:
            logger.warning("Gemini request failed: %s", exc)
            return ""

        text = getattr(response, "text", "") or ""
        return text.strip()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    client = GeminiLLMClient()
    sample_prompt = "Explain how AI works in a few words."
    result = client.generate(prompt=sample_prompt)
    print("Prompt:", sample_prompt)
    print("Response:", result or "<empty response>")

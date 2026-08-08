import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from app.ai.providers.base import BaseAIProvider
from pydantic import BaseModel
from typing import Type

load_dotenv("config/.env")

class GeminiProvider(BaseAIProvider):
    def __init__(self):
        self.client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

    def generate_structured(self, prompt: str, schema: Type[BaseModel]) -> BaseModel:
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema
        )
        response = self.client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=config
        )
        return schema.model_validate_json(response.text)

    def generate(self, prompt: str) -> str:
        response = self.client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        return response.text

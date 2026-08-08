import os
import json
import time
from dotenv import load_dotenv
from groq import Groq
from app.ai.providers.base import BaseAIProvider
from pydantic import BaseModel
from typing import Type

load_dotenv("config/.env")

class GroqProvider(BaseAIProvider):
    # Use a more capable model by default — llama-3.1-8b-instant fails to produce
    # the required nested JSON structure for complex schemas (JobIntelligence sub-object).
    def __init__(self, model_name="llama-3.3-70b-versatile"):
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        self.model_name = model_name

    def generate_structured(self, prompt: str, schema: Type[BaseModel]) -> BaseModel:
        # Inject schema instructions into the prompt to ensure JSON output matches Pydantic
        schema_json = json.dumps(schema.model_json_schema())
        enhanced_prompt = f"{prompt}\n\nYou MUST respond in pure JSON format matching this JSON schema: {schema_json}"

        chat_completion = self.client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": "You are a helpful assistant that strictly outputs a single JSON object matching the requested schema. Output only the JSON object, nothing else."
                },
                {
                    "role": "user",
                    "content": enhanced_prompt,
                }
            ],
            model=self.model_name,
            response_format={"type": "json_object"},
        )

        response_text = chat_completion.choices[0].message.content

        # Defensive: some models wrap the object in a list — unwrap it.
        try:
            parsed = json.loads(response_text)
            if isinstance(parsed, list) and len(parsed) == 1 and isinstance(parsed[0], dict):
                response_text = json.dumps(parsed[0])
        except json.JSONDecodeError:
            pass

        return schema.model_validate_json(response_text)

    def generate(self, prompt: str) -> str:
        chat_completion = self.client.chat.completions.create(
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            model="llama-3.1-8b-instant"
        )
        return chat_completion.choices[0].message.content

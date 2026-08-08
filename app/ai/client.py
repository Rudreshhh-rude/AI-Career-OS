import os

from dotenv import load_dotenv
from google import genai


load_dotenv("config/.env")


class GeminiClient:

    def __init__(self):

        self.client = genai.Client(
            api_key=os.getenv("GEMINI_API_KEY")
        )


    def generate(self, prompt, response_schema=None):

        try:
            
            config_kwargs = {}
            if response_schema:
                from google.genai import types
                config_kwargs["response_mime_type"] = "application/json"
                config_kwargs["response_schema"] = response_schema
                
                config = types.GenerateContentConfig(**config_kwargs)
            else:
                config = None

            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=config
            )

            return response.text


        except Exception as e:
            print(f"Gemini error: {e}")
            raise
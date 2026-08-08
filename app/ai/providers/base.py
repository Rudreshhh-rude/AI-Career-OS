from abc import ABC, abstractmethod
from typing import Type
from pydantic import BaseModel

class BaseAIProvider(ABC):
    @abstractmethod
    def generate_structured(self, prompt: str, schema: Type[BaseModel]) -> BaseModel:
        """
        Generates structured output conforming to the provided Pydantic schema.
        Must raise exceptions on failure (rate limits, malformed responses, etc) so that
        the analyzer can handle job statuses appropriately.
        """
        pass

    @abstractmethod
    def generate(self, prompt: str) -> str:
        """
        Generates unstructured text output.
        """
        pass

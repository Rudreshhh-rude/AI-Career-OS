from abc import ABC, abstractmethod
from typing import List

from app.models import Job


class JobSource(ABC):

    @abstractmethod
    async def fetch_jobs(self, session) -> List[Job]:
        """
        Fetch jobs from the source using the provided aiohttp session.
        """
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """
        Source name.
        """
        pass
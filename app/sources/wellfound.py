from app.models import Job
from app.sources.base import JobSource

class WellfoundSource(JobSource):
    @property
    def name(self) -> str:
        return "Wellfound"

    async def fetch_jobs(self, session):
        raise NotImplementedError("Wellfound scraper requires advanced bypassing. Disabled for now.")

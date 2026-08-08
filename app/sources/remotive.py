import aiohttp
from app.models import Job
from app.sources.base import JobSource

class RemotiveSource(JobSource):
    @property
    def name(self) -> str:
        return "Remotive"

    async def fetch_jobs(self, session):
        url = "https://remotive.com/api/remote-jobs"
        
        try:
            async with session.get(url) as response:
                response.raise_for_status()
                data = await response.json()
                
                jobs = []
                for item in data.get("jobs", []):
                    jobs.append(
                        Job(
                            title=item["title"],
                            company=item["company_name"],
                            location=item["candidate_required_location"],
                            url=item["url"],
                            source=self.name,
                            description=item.get("description", "")
                        )
                    )
                return jobs
        except Exception as e:
            print(f"Failed to fetch Remotive: {e}")
            return []
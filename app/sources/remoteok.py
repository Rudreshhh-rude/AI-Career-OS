import aiohttp
from app.models import Job
from app.sources.base import JobSource

class RemoteOKSource(JobSource):
    @property
    def name(self) -> str:
        return "RemoteOK"

    async def fetch_jobs(self, session):
        url = "https://remoteok.com/api"
        headers = {"User-Agent": "Mozilla/5.0"}
        
        try:
            async with session.get(url, headers=headers) as response:
                response.raise_for_status()
                data = await response.json()
                
                jobs = []
                # Index 1 usually starts the jobs array for remoteok
                for item in data[1:]:
                    if "title" in item and "company" in item:
                        jobs.append(
                            Job(
                                title=item["title"],
                                company=item["company"],
                                location=item.get("location", "Remote"),
                                url=item.get("url", ""),
                                source=self.name,
                                description=item.get("description", "")
                            )
                        )
                return jobs
        except Exception as e:
            print(f"Failed to fetch RemoteOK: {e}")
            return []

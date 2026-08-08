import aiohttp
from app.models import Job
from app.sources.base import JobSource
from app.config.manager import config

class GreenhouseSource(JobSource):
    @property
    def name(self) -> str:
        return "Greenhouse"

    async def fetch_jobs(self, session):
        sources = config.load("sources.yaml") or {}
        target_boards = sources.get("greenhouse", [])
        
        startups_cfg = config.load("startups.yaml") or {}
        for startup in startups_cfg.get("startups", []):
            if startup.get("board_type") == "greenhouse":
                slug = startup.get("board_slug")
                if slug and slug not in target_boards:
                    target_boards.append(slug)
        
        jobs = []
        headers = {"User-Agent": "Mozilla/5.0"}
        
        for board in target_boards:
            url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs"
            try:
                async with session.get(url, headers=headers) as response:
                    if response.status != 200:
                        continue
                        
                    data = await response.json()
                    for item in data.get("jobs", []):
                        location = item.get("location", {}).get("name", "Unknown")
                        jobs.append(
                            Job(
                                title=item["title"],
                                company=board.title(),
                                location=location,
                                url=item["absolute_url"],
                                source=f"{self.name} ({board.title()})"
                            )
                        )
            except Exception as e:
                print(f"Failed to fetch Greenhouse board {board}: {e}")
                
        return jobs

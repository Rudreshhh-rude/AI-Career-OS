import aiohttp
from app.models import Job
from app.sources.base import JobSource
from app.config.manager import config

import re

class GreenhouseSource(JobSource):
    def __init__(self, companies=None):
        self.companies = companies

    @property
    def name(self) -> str:
        return "Greenhouse"

    async def fetch_jobs(self, session):
        target_boards = self.companies
        if target_boards is None:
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
            url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"
            try:
                async with session.get(url, headers=headers, timeout=15) as response:
                    if response.status != 200:
                        print(f"[{self.name}] Failed to fetch {board}: HTTP {response.status}")
                        continue
                        
                    data = await response.json()
                    for item in data.get("jobs", []):
                        location = item.get("location", {}).get("name", "Unknown")
                        content_html = item.get("content", "")
                        # Remove html tags
                        description = re.sub('<[^<]+>', ' ', content_html)
                        description = re.sub(r'\s+', ' ', description).strip()
                        # Some formatting cleanup
                        description = description.replace('&nbsp;', ' ').replace('&amp;', '&')

                        jobs.append(
                            Job(
                                title=item.get("title", "Unknown Role"),
                                company=board.title(),
                                location=location,
                                url=item.get("absolute_url", ""),
                                source=f"{self.name} ({board.title()})",
                                description=description
                            )
                        )
            except Exception as e:
                print(f"[{self.name}] Failed to fetch Greenhouse board {board}: {e}")
                
        return jobs

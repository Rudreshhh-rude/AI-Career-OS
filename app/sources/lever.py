import aiohttp
from app.models import Job
from app.sources.base import JobSource
from app.config.manager import config

class LeverSource(JobSource):
    @property
    def name(self) -> str:
        return "Lever"

    async def fetch_jobs(self, session):
        sources = config.load("sources.yaml") or {}
        target_companies = sources.get("lever", [])
        
        startups_cfg = config.load("startups.yaml") or {}
        for startup in startups_cfg.get("startups", []):
            if startup.get("board_type") == "lever":
                slug = startup.get("board_slug")
                if slug and slug not in target_companies:
                    target_companies.append(slug)
        
        jobs = []
        headers = {"User-Agent": "Mozilla/5.0"}
        
        for company in target_companies:
            url = f"https://api.lever.co/v0/postings/{company}"
            try:
                async with session.get(url, headers=headers) as response:
                    if response.status != 200:
                        continue
                        
                    data = await response.json()
                    for item in data:
                        location = item.get("categories", {}).get("location", "Unknown")
                        jobs.append(
                            Job(
                                title=item.get("text", "Unknown Role"),
                                company=company.title(),
                                location=location,
                                url=item.get("hostedUrl", ""),
                                source=f"{self.name} ({company.title()})",
                                description=item.get("descriptionPlain", "")
                            )
                        )
            except Exception as e:
                print(f"Failed to fetch Lever board {company}: {e}")
                
        return jobs

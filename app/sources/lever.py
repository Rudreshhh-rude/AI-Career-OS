import aiohttp
from app.models import Job
from app.sources.base import JobSource
from app.config.manager import config

class LeverSource(JobSource):
    def __init__(self, companies=None):
        self.companies = companies

    @property
    def name(self) -> str:
        return "Lever"

    async def fetch_jobs(self, session):
        target_companies = self.companies
        if target_companies is None:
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
                async with session.get(url, headers=headers, timeout=15) as response:
                    if response.status != 200:
                        print(f"[{self.name}] Failed to fetch {company}: HTTP {response.status}")
                        continue
                        
                    data = await response.json()
                    for item in data:
                        categories = item.get("categories", {})
                        location = categories.get("location", "Unknown")
                        emp_type = categories.get("commitment", "")
                        
                        jobs.append(
                            Job(
                                title=item.get("text", "Unknown Role"),
                                company=company.title(),
                                location=location,
                                url=item.get("hostedUrl", ""),
                                source=f"{self.name} ({company.title()})",
                                description=item.get("descriptionPlain", ""),
                                employment_type=emp_type
                            )
                        )
            except Exception as e:
                print(f"[{self.name}] Failed to fetch Lever board {company}: {e}")
                
        return jobs

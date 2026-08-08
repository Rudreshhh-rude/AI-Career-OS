import aiohttp
import re
from app.models import Job
from app.sources.base import JobSource
from app.config.manager import config

class YCSource(JobSource):
    @property
    def name(self) -> str:
        return "YC (HN Jobs)"

    async def fetch_jobs(self, session):
        sources = config.load("sources.yaml")
        top_count = sources.get("yc", {}).get("top_count", 30)
        
        top_jobs_url = "https://hacker-news.firebaseio.com/v0/jobstories.json"
        
        try:
            async with session.get(top_jobs_url) as response:
                response.raise_for_status()
                job_ids = await response.json()
        except Exception as e:
            print(f"Failed to fetch YC top jobs: {e}")
            return []
            
        jobs = []
        for job_id in job_ids[:top_count]:
            try:
                item_url = f"https://hacker-news.firebaseio.com/v0/item/{job_id}.json"
                async with session.get(item_url) as item_resp:
                    item_resp.raise_for_status()
                    item = await item_resp.json()
                    
                    if item and item.get("type") == "job":
                        title = item.get("title", "")
                        url = item.get("url", f"https://news.ycombinator.com/item?id={job_id}")
                        
                        match = re.match(r"^(.*?)(?:\s+\(YC|\s+is hiring|\s+hiring)", title, re.IGNORECASE)
                        company = match.group(1).strip() if match else "YC Startup"
                        
                        jobs.append(
                            Job(
                                title=title,
                                company=company,
                                location="Flexible",
                                url=url,
                                source=self.name,
                                description=item.get("text", "")
                            )
                        )
            except Exception:
                continue
                
        return jobs

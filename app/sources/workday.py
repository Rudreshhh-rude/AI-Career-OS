import aiohttp
from typing import List, Dict, Any, Optional
from app.models import Job
from app.sources.base import JobSource
from app.config.manager import config
from app.utils.logger import logger

class WorkdaySource(JobSource):
    """
    Generic Workday connector supporting multiple enterprise tenants configured in sources.yaml.
    """

    def __init__(self, boards: Optional[List[Dict[str, Any]]] = None):
        self.boards = boards

    @property
    def name(self) -> str:
        return "Workday"

    def get_configured_boards(self) -> List[Dict[str, Any]]:
        if self.boards is not None:
            return self.boards
        
        sources_cfg = config.load("sources.yaml") or {}
        return sources_cfg.get("workday", [])

    @staticmethod
    def normalize_job_item(item: Dict[str, Any], company: str, host: str, site: str) -> Job:
        """
        Normalize a raw Workday job posting dictionary into the application's standard Job model.
        """
        title = item.get("title", "Unknown Role").strip()
        external_path = item.get("externalPath", "")
        
        if external_path.startswith("http://") or external_path.startswith("https://"):
            url = external_path
        elif external_path.startswith("/"):
            url = f"https://{host}/en-US/{site}{external_path}"
        elif external_path:
            url = f"https://{host}/en-US/{site}/{external_path}"
        else:
            url = f"https://{host}/en-US/{site}"
            
        location = item.get("locationsText")
        bullet_fields = item.get("bulletFields", [])
        if not location and bullet_fields:
            location = bullet_fields[0]
        if not location:
            location = "Unknown"
            
        posted_on = item.get("postedOn", "")
        bullet_str = " | ".join(bullet_fields) if bullet_fields else ""
        
        desc_parts = [f"Job Title: {title}", f"Company: {company}", f"Location: {location}"]
        if posted_on:
            desc_parts.append(f"Posted: {posted_on}")
        if bullet_str:
            desc_parts.append(f"Details: {bullet_str}")
        description = "\n".join(desc_parts)

        return Job(
            title=title,
            company=company,
            location=location,
            url=url,
            source=f"Workday ({company})",
            description=description
        )

    async def fetch_jobs(self, session: aiohttp.ClientSession) -> List[Job]:
        target_boards = self.get_configured_boards()
        jobs: List[Job] = []

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Content-Type": "application/json"
        }

        for board in target_boards:
            if not isinstance(board, dict):
                continue

            company = board.get("company", "Unknown")
            host = board.get("host")
            site = board.get("site")
            enabled = board.get("enabled", True)

            if not enabled or not host or not site:
                logger.info(f"[{self.name}] Skipping disabled/unconfigured board: {company}")
                continue

            tenant = host.split(".")[0]
            endpoint = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
            
            limit = board.get("limit", 20)
            max_pages = board.get("max_pages", 2)
            offset = 0
            page = 0

            while page < max_pages:
                payload = {
                    "appliedFacets": {},
                    "limit": limit,
                    "offset": offset,
                    "searchText": ""
                }
                
                try:
                    async with session.post(endpoint, json=payload, headers=headers, timeout=15) as response:
                        if response.status != 200:
                            logger.error(f"[{self.name}] {company} endpoint returned HTTP {response.status}")
                            break

                        data = await response.json()
                        job_postings = data.get("jobPostings", [])
                        total = data.get("total", 0)

                        if not job_postings:
                            break

                        for item in job_postings:
                            job = self.normalize_job_item(item, company, host, site)
                            jobs.append(job)

                        offset += len(job_postings)
                        page += 1

                        if offset >= total:
                            break

                except Exception as e:
                    logger.error(f"[{self.name}] Error fetching {company} ({endpoint}): {e}")
                    break

        return jobs

import re
import aiohttp
from tenacity import retry, stop_after_attempt, wait_exponential
from bs4 import BeautifulSoup
from app.config.manager import config

network_cfg = config.load("network.yaml") or {}
net = network_cfg.get("network", {})
MAX_RETRIES = net.get("retries", 3)
BACKOFF_MIN = net.get("retry_backoff_min", 2)
BACKOFF_MAX = net.get("retry_backoff_max", 10)

from app.enrichment.rules import (
    extract_skills,
    is_fresher_friendly,
)

class JobParser:

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0"
        )
    }

    @retry(stop=stop_after_attempt(MAX_RETRIES), wait=wait_exponential(multiplier=1, min=BACKOFF_MIN, max=BACKOFF_MAX))
    async def enrich(self, session, job):
        text = job.description

        # Only scrape if description missing
        if not text:
            try:
                # 1. Direct API extraction for Greenhouse if we missed it
                if "boards.greenhouse.io" in job.url:
                    # Example URL: https://boards.greenhouse.io/vercel/jobs/5234234
                    parts = job.url.split("/")
                    if len(parts) >= 6 and parts[3] != "embed":
                        board = parts[3]
                        job_id = parts[5]
                        api_url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job_id}"
                        async with session.get(api_url, headers=self.HEADERS, timeout=15) as response:
                            if response.status == 200:
                                data = await response.json()
                                html_content = data.get("content", "")
                                text = BeautifulSoup(html_content, "lxml").get_text(" ", strip=True)
                
                # 2. Existing HTML fallback for others
                if not text:
                    async with session.get(
                        job.url,
                        headers=self.HEADERS,
                        timeout=15,
                    ) as response:
                        response.raise_for_status()
                        html = await response.text()
                        
                        # Just in case we need content type for diagnostic logs
                        content_type = response.headers.get('Content-Type', '')

                    soup = BeautifulSoup(html, "lxml")
                    text = soup.get_text(" ", strip=True)
                    
            except Exception as e:
                print(f"[DESCRIPTION FETCH]")
                print(f"Company: {job.company}")
                print(f"Source: {job.source}")
                print(f"URL: {job.url}")
                print(f"HTTP status: {getattr(e, 'status', 'N/A')}")
                print(f"Content-Type: N/A")
                print(f"Response length: 0")
                print(f"Failure reason: {e}")
                text = ""

        # Validate description
        text_lower = text.lower()
        invalid_phrases = [
            "you need to enable javascript",
            "please enable javascript",
            "access denied",
            "job not found",
            "no longer available",
            "position has been closed",
            "404 not found"
        ]
        is_invalid = not text or len(text) < 100 or any(p in text_lower for p in invalid_phrases)
        if is_invalid:
            job.is_valid = False
            job.description = "INVALID_DESCRIPTION"
            print(f"[DESCRIPTION FETCH]")
            print(f"Company: {job.company}")
            print(f"Source: {job.source}")
            print(f"URL: {job.url}")
            print(f"HTTP status: 200 (Parsed)")
            print(f"Content-Type: text/html")
            print(f"Response length: {len(text)}")
            print(f"Failure reason: Invalid or JS-blocked content detected.")
            return job
        else:
            job.is_valid = True
            print(f"[DESCRIPTION FETCH SUCCESS]")
            print(f"Company: {job.company}")
            print(f"Source: {job.source}")
            print(f"Description length: {len(text)}")

        text = re.sub(r"\s+", " ", text)
        job.description = text


        # Rule extraction

        job.skills = extract_skills(text)

        job.fresher_friendly = (
            is_fresher_friendly(text)
        )


        return job
import aiohttp
import asyncio
from bs4 import BeautifulSoup
import re
from app.models import Job
from app.sources.base import JobSource

class ELitmusSource(JobSource):
    @property
    def name(self) -> str:
        return "eLitmus"

    async def fetch_jobs(self, session: aiohttp.ClientSession) -> list[Job]:
        base_url = "https://www.elitmus.com/jobs"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        
        jobs = []
        # Conservatively paginate, stop if no jobs found
        max_pages = 5
        
        for page in range(1, max_pages + 1):
            url = f"{base_url}?page={page}"
            try:
                # Use to_thread if beautifulsoup blocking is a concern, but it's fast enough. 
                # eLitmus returns standard HTML, no need for complex headless browsers.
                async with session.get(url, headers=headers) as response:
                    if response.status != 200:
                        break
                        
                    html = await response.text()
                    
                    # Offload HTML parsing to a thread to not block the event loop
                    page_jobs = await asyncio.to_thread(self._parse_html, html)
                    
                    if not page_jobs:
                        break
                        
                    jobs.extend(page_jobs)
                    
            except Exception as e:
                print(f"eLitmus Error on page {page}: {e}")
                break
                
            await asyncio.sleep(1) # Polite delay
            
        return jobs

    def _parse_html(self, html: str) -> list[Job]:
        soup = BeautifulSoup(html, "html.parser")
        cards = soup.find_all("div", class_="px-2")
        
        parsed_jobs = []
        for card in cards:
            try:
                a_tag = card.find("a", href=True)
                if not a_tag or not a_tag['href'].startswith('/jobs/'):
                    continue
                    
                title = a_tag.text.strip()
                url = "https://www.elitmus.com" + a_tag['href']
                
                company_div = card.find("h6").find_next_sibling("div")
                company = company_div.text.strip() if company_div else "Unknown"
                
                span = card.find("span", class_="text-secondary")
                
                employment_type = "Full Time"
                location = "India"
                experience = ""
                salary = ""
                description = ""
                
                if span:
                    parts = [p.strip() for p in span.get_text(separator='|', strip=True).split('|')]
                    # eLitmus typically formats: [Type, Location, Experience, Salary...]
                    # Let's map them heuristically
                    for part in parts:
                        part_lower = part.lower()
                        if "time" in part_lower or "intern" in part_lower or "contract" in part_lower:
                            employment_type = part
                        elif "lpa" in part_lower or "per month" in part_lower or part.replace(',','').replace('.','').replace('\u20b9','').replace(' ','').isdigit():
                            salary += f" {part}"
                        elif "fresher" in part_lower or "experience" in part_lower or "batch" in part_lower or "20" in part:
                            experience = part
                        else:
                            # Mostly locations are left, like "Bangalore, Karnataka, India"
                            if len(part) > 3 and not salary: # Location usually comes before salary
                                location = part
                    
                    # Use the raw text as description so P4 can still extract some keywords if present
                    description = " | ".join(parts)
                    
                parsed_jobs.append(
                    Job(
                        title=title,
                        company=company,
                        location=location,
                        url=url,
                        source=self.name,
                        description=description,
                        salary=salary.strip(),
                        employment_type=employment_type,
                        experience=experience
                    )
                )
            except Exception:
                continue
                
        return parsed_jobs

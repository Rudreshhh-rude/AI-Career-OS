import asyncio
import urllib.request
from bs4 import BeautifulSoup
from app.models import Job
from app.sources.base import JobSource

class InternshalaSource(JobSource):
    @property
    def name(self) -> str:
        return "Internshala"

    async def fetch_jobs(self, session):
        # Broad technical discovery scope
        urls = [
            "https://internshala.com/internships/software-development,machine-learning,artificial-intelligence,data-science,python,backend-development,full-stack-development,computer-vision,nlp-internship/",
            "https://internshala.com/internships/embedded-systems,electronics,iot,robotics,fpga,vlsi,research-internship/"
        ]
        
        jobs = []
        for url in urls:
            try:
                # Use asyncio.to_thread with urllib to bypass aiohttp CSP header limits
                html = await asyncio.to_thread(self._fetch_html, url)
                if not html:
                    continue
                    
                soup = BeautifulSoup(html, "lxml")
                job_cards = soup.select(".individual_internship")
                
                for card in job_cards:
                    try:
                        # Skip if not active
                        if "is_active" in card.get("class", []):
                            continue
                            
                        title_elem = card.select_one(".job-title-href")
                        if not title_elem:
                            continue
                        
                        title = title_elem.get_text(strip=True)
                        job_url = "https://internshala.com" + title_elem.get("href", "")
                        
                        company_elem = card.select_one(".company-name")
                        company = company_elem.get_text(strip=True) if company_elem else "Unknown"
                        
                        loc_elem = card.select_one(".locations")
                        location = loc_elem.get_text(strip=True) if loc_elem else "India"
                        
                        # Remote check
                        if "Work From Home" in location:
                            loc_rest = location.replace('Work From Home', '').strip(', ')
                            location = f"Remote, {loc_rest}" if loc_rest else "Remote"
                            
                        stipend_elem = card.select_one(".stipend")
                        stipend = stipend_elem.get_text(strip=True) if stipend_elem else ""
                        
                        job_type = card.get("employment_type", "internship")
                        
                        # Note: Not hardcoding fresher_friendly or eligible_2028.
                        # Leave them to the P4 scorer unless explicit.
                        
                        jobs.append(Job(
                            title=title,
                            company=company,
                            location=location,
                            url=job_url,
                            source=self.name,
                            description="",  # Let enrichment pipeline handle description later if needed
                            salary=stipend,
                            employment_type=job_type
                        ))
                    except Exception as e:
                        # print(f"Internshala card parse error: {e}")
                        continue
            except Exception as e:
                print(f"Internshala fetch error: {e}")
                
        return jobs

    def _fetch_html(self, url: str) -> str:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode('utf-8', errors='ignore')

import aiohttp
from bs4 import BeautifulSoup
from app.models import Job
from app.sources.base import JobSource

class InternshalaSource(JobSource):
    @property
    def name(self) -> str:
        return "Internshala"

    async def fetch_jobs(self, session):
        # Focus on technical internships
        urls = [
            "https://internshala.com/internships/software-development,machine-learning,artificial-intelligence,data-science,python-internship/"
        ]
        
        jobs = []
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        for url in urls:
            try:
                async with session.get(url, headers=headers) as resp:
                    if resp.status != 200:
                        continue
                    html = await resp.text()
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
                            
                            jobs.append(Job(
                                title=title,
                                company=company,
                                location=location,
                                url=job_url,
                                source=self.name,
                                description=""  # Fetched later by parser
                            ))
                        except Exception as e:
                            continue
            except Exception as e:
                print(f"Internshala fetch error: {e}")
                
        return jobs

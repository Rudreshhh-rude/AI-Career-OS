import aiohttp
import asyncio
from typing import List
from app.models import Job
from app.sources.base import JobSource

class UnstopSource(JobSource):
    @property
    def name(self) -> str:
        return "Unstop"

    async def fetch_jobs(self, session: aiohttp.ClientSession) -> List[Job]:
        categories = ["internships", "jobs"]
        pages_per_category = 5
        per_page = 100
        
        all_jobs = []
        
        for category in categories:
            fetched_count = 0
            newest_date = None
            oldest_date = None
            oldest_page = 0
            
            for page in range(1, pages_per_category + 1):
                url = f"https://unstop.com/api/public/opportunity/search-result?opportunity={category}&page={page}&per_page={per_page}"
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                }
                try:
                    async with session.get(url, headers=headers, timeout=15) as resp:
                        if resp.status != 200:
                            print(f"[UNSTOP] Failed to fetch {category} page {page}. Status: {resp.status}")
                            continue
                            
                        data = await resp.json()
                        jobs_data = data.get("data", {}).get("data", [])
                        
                        if not jobs_data:
                            # Empty page, stop pagination early
                            break
                            
                        for item in jobs_data:
                            try:
                                title = item.get("title")
                                if not title:
                                    continue
                                
                                org = item.get("organisation") or {}
                                company = org.get("name") or "Unstop"
                                
                                seo_url = item.get("seo_url", "")
                                if seo_url and not seo_url.startswith("http"):
                                    # Fallback if seo_url is just a slug
                                    job_url = f"https://unstop.com/{category}/{seo_url}"
                                else:
                                    job_url = seo_url or f"https://unstop.com/{category}"
                                    
                                description = item.get("details") or ""
                                
                                # Location
                                locations = item.get("locations", [])
                                if locations and isinstance(locations, list):
                                    loc_names = [loc.get("name") for loc in locations if isinstance(loc, dict) and loc.get("name")]
                                    location = ", ".join(loc_names) if loc_names else "India"
                                else:
                                    location = "India"
                                    
                                # Remote
                                job_detail = item.get("jobDetail") or {}
                                work_type = job_detail.get("type", "")
                                if work_type == "wfh":
                                    location = "Remote, " + location
                                    
                                # Coverage logging prep
                                app_date = item.get("approved_date")
                                if app_date:
                                    if newest_date is None:
                                        newest_date = app_date
                                    oldest_date = app_date
                                    oldest_page = page
                                
                                job = Job(
                                    title=title,
                                    company=company,
                                    location=location,
                                    url=job_url,
                                    source=self.name,
                                    description=description
                                )
                                all_jobs.append(job)
                                fetched_count += 1
                                
                            except Exception as e:
                                print(f"[UNSTOP] Error parsing item in {category}: {e}")
                                continue
                                
                except Exception as e:
                    print(f"[UNSTOP] HTTP/API error on {category} page {page}: {e}")
                    # Continue where reasonably possible
                    continue
            
            # Print Coverage Observability
            print(f"\nUnstop {category}:")
            print(f"pages={pages_per_category}")
            print(f"fetched={fetched_count}")
            if newest_date and oldest_date:
                print(f"newest={newest_date}")
                print(f"oldest={oldest_date} (page {oldest_page})")
            else:
                print("Coverage boundary could not be determined (missing approved_date).")
                
        return all_jobs

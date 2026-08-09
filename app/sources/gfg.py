import json
from app.models import Job
from app.sources.base import JobSource
import asyncio

class GFGSource(JobSource):
    @property
    def name(self) -> str:
        return "GeeksforGeeks"

    async def fetch_jobs(self, session):
        # We will conservatively fetch up to 5 pages
        max_pages = 5
        base_url = "https://practiceapi.geeksforgeeks.org/api/v1/jobs/?page="
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        
        jobs = []
        
        for page in range(1, max_pages + 1):
            url = f"{base_url}{page}"
            try:
                # Add a small delay to avoid hammering the endpoint
                if page > 1:
                    await asyncio.sleep(1)
                    
                async with session.get(url, headers=headers) as response:
                    response.raise_for_status()
                    data = await response.json()
                    
                    results = data.get("results", [])
                    
                    # Stop if we hit a page with no results
                    if not results:
                        break
                        
                    for item in results:
                        # Normalize Title
                        title_obj = item.get('designation') or item.get('title')
                        title = title_obj.get('text') if isinstance(title_obj, dict) else str(title_obj)
                        
                        # Normalize Company
                        org = item.get('organization', {})
                        company = org.get('name') if isinstance(org, dict) else str(org)
                        
                        # Normalize Location
                        loc = item.get('location', [])
                        if isinstance(loc, list):
                            location = ", ".join(loc)
                        else:
                            location = str(loc)
                            
                        # Normalize URL
                        url = item.get('apply_link') or f"https://practice.geeksforgeeks.org/jobs/{item.get('slug', '')}"
                        
                        # Normalize Description
                        desc_obj = item.get('description', '')
                        description = desc_obj.get('text') if isinstance(desc_obj, dict) else str(desc_obj)
                        
                        jobs.append(
                            Job(
                                title=title,
                                company=company,
                                location=location,
                                url=url,
                                source=self.name,
                                description=description
                            )
                        )
            except Exception as e:
                print(f"Failed to fetch GFG page {page}: {e}")
                # We break instead of continuing to avoid hammering if there is a persistent error
                break
                
        return jobs

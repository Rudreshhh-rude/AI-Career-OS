import asyncio
import sys
import os
import re
import aiohttp

# Increase regex cache because scorer.py uses ~1000 unique regexes!
re._MAXCACHE = 2048

def _score_job(j):
    import re
    if j.description:
        desc = re.sub(r'<[^>]+>', ' ', j.description)
        desc = re.sub(r'\s+', ' ', desc)
        j.description = desc[:3000]
    # Re-instantiate scorer to ensure thread safety
    from app.ranking.scorer import JobScorer
    s = JobScorer()
    s.score(j)
    return j

from pprint import pprint
from app.sources.lever import LeverSource
from app.sources.greenhouse import GreenhouseSource
from app.sources.ashby import AshbySource
from app.ranking.scorer import JobScorer
from app.utils.db_handler import remove_duplicates

sys.stdout.reconfigure(encoding='utf-8')

async def run_audit():
    print("--- ATS Expansion Audit ---")
    
    # Initialize components
    scorer = JobScorer()
    sources = [LeverSource(), GreenhouseSource(), AshbySource()]
    
    raw_jobs = []
    
    timeout = aiohttp.ClientTimeout(total=30)
    session = aiohttp.ClientSession(timeout=timeout)
    for source in sources:
        print(f"Fetching from {source.name}...", flush=True)
        try:
            jobs = await source.fetch_jobs(session)
            print(f"  -> Fetched {len(jobs)} jobs", flush=True)
            raw_jobs.extend(jobs)
        except Exception as e:
            print(f"  -> Failed to fetch: {e}", flush=True)
            
    print(f"Closing session...", flush=True)
    await session.close()
    print(f"\nTotal Raw Listings: {len(raw_jobs)}", flush=True)
    
    # Deduplicate against DB
    new_jobs = remove_duplicates(raw_jobs)
    duplicates = len(raw_jobs) - len(new_jobs)
    print(f"New Listings: {len(new_jobs)}")
    print(f"Duplicates: {duplicates}")
    
    if not new_jobs:
        print("No new jobs found. Try clearing the database if you want to test scoring.")
        return
        
    # Calculate metrics on NEW jobs
    metrics = {
        "India/Remote": 0,
        "Internship/0-2 YOE": 0,
        "AI/SWE/ECE/Embedded": 0
    }
    
    for j in new_jobs:
        title = j.title.lower()
        loc = j.location.lower()
        
        # Location
        if 'india' in loc or 'remote' in loc or 'bangalore' in loc or 'bengaluru' in loc or 'noida' in loc or 'hyderabad' in loc or 'pune' in loc or 'delhi' in loc or 'mumbai' in loc or 'chennai' in loc or 'gurgaon' in loc or 'gurugram' in loc:
            metrics["India/Remote"] += 1
            
        # Level
        if 'intern' in title or 'fresher' in title or 'college' in title or 'grad' in title or 'trainee' in title:
            metrics["Internship/0-2 YOE"] += 1
            
        # Tech
        if any(kw in title for kw in ['software', 'ai', 'data', 'developer', 'engineer', 'machine learning', 'embedded', 'hardware', 'firmware', 'ece', 'vlsi', 'soc']):
            metrics["AI/SWE/ECE/Embedded"] += 1
            
    print("\nMetrics on NEW jobs:")
    for k, v in metrics.items():
        print(f"  {k}: {v}")
        
    print(f"\nScoring new jobs with P4.1 Scorer...", flush=True)
    
    import concurrent.futures

    scored_jobs = []
    total = len(new_jobs)
    with concurrent.futures.ProcessPoolExecutor(max_workers=8) as executor:
        for idx, j in enumerate(executor.map(_score_job, new_jobs, chunksize=100)):
            scored_jobs.append(j)
            if idx > 0 and idx % 500 == 0:
                print(f"  -> Scored {idx}/{total} jobs...", flush=True)
        
    # Sort
    scored_jobs.sort(key=lambda j: j.pre_ai_rank, reverse=True)
    
    print("\n--- TOP 30 NEW JOBS ---")
    for i, j in enumerate(scored_jobs[:30]):
        print(f"{i+1}. [{j.pre_ai_rank}] {j.title} @ {j.company}")
        print(f"   Location: {j.location}")
        print(f"   Source: {j.source}")
        print(f"   URL: {j.url}\n")
        
if __name__ == "__main__":
    asyncio.run(run_audit())

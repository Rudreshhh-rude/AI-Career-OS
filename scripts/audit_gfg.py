import asyncio
import aiohttp
from app.sources.gfg import GFGSource
from app.utils.db_handler import init_db, remove_duplicates, save_jobs
from app.ranking.scorer import JobScorer
from collections import Counter

async def run_audit():
    init_db()
    
    source = GFGSource()
    print(f"Starting audit for {source.name}...")
    
    timeout = aiohttp.ClientTimeout(total=30)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            jobs = await source.fetch_jobs(session)
    except Exception as e:
        print(f"Failed to fetch: {e}")
        return

    print(f"\n--- Discovered {len(jobs)} total listings from {source.name} ---")
    if not jobs:
        print("No jobs found. Exiting.")
        return
        
    unique_jobs = remove_duplicates(jobs)
    duplicates = len(jobs) - len(unique_jobs)
    
    print(f"Duplicates removed: {duplicates}")
    print(f"New jobs to insert: {len(unique_jobs)}")
    
    if unique_jobs:
        save_jobs(unique_jobs)
        print("Successfully inserted new jobs into DB.")
    else:
        print("No new jobs to insert.")
        
    # Categorization and Scoring
    scorer = JobScorer()
    
    ai_ml_count = 0
    swe_count = 0
    ece_count = 0
    other_count = 0
    
    scored_jobs = []
    
    for job in unique_jobs:
        scored = scorer.score(job)
        scored_jobs.append((scored.pre_ai_rank, job))
        
        # Simple string matching for categorization audit
        text = f"{job.title} {job.description}".lower()
        if any(kw in text for kw in ["machine learning", "ai", "artificial intelligence", "data scientist", "data engineer", "nlp", "computer vision", "llm"]):
            ai_ml_count += 1
        elif any(kw in text for kw in ["software", "developer", "backend", "frontend", "full stack", "sde"]):
            swe_count += 1
        elif any(kw in text for kw in ["embedded", "firmware", "electronics", "hardware", "vlsi", "fpga", "robotics"]):
            ece_count += 1
        else:
            other_count += 1
            
    print("\n--- Category Distribution (of new jobs) ---")
    print(f"AI/ML/Data: {ai_ml_count}")
    print(f"Software Engineering: {swe_count}")
    print(f"ECE/Embedded/Hardware: {ece_count}")
    print(f"Other/Unknown: {other_count}")
    
    # Sort by score descending
    scored_jobs.sort(key=lambda x: x[0], reverse=True)
    
    print("\n--- Top 20 Jobs by P4 Score ---")
    for idx, (score, job) in enumerate(scored_jobs[:20], 1):
        print(f"{idx:02d}. [Score: {score:.1f}] {job.title} @ {job.company}")
        if job.location:
            print(f"    Location: {job.location}")
        if job.salary:
            print(f"    Salary: {job.salary}")
        print(f"    URL: {job.url}")

if __name__ == "__main__":
    asyncio.run(run_audit())

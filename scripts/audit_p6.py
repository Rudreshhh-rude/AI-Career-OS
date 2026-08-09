import asyncio
import aiohttp
import os
import sys

# Ensure project root is in PYTHONPATH
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from collections import defaultdict
from app.utils.db_handler import init_db, remove_duplicates, get_new_jobs, save_jobs
from app.sources.lever import LeverSource
from app.sources.greenhouse import GreenhouseSource
from app.ranking.scorer import JobScorer
from app.config.manager import config

def is_india_remote(loc):
    if not loc:
        return False
    loc = loc.lower()
    return "india" in loc or "remote" in loc or "bangalore" in loc or "bengaluru" in loc or "hyderabad" in loc or "pune" in loc or "mumbai" in loc or "noida" in loc or "gurgaon" in loc

def is_technical(title):
    if not title:
        return False
    title = title.lower()
    tech_terms = ["software", "engineer", "data", "machine learning", "ai ", "backend", "full stack", "embedded", "hardware", "firmware", "robotics", "electronics", "ece", "developer"]
    return any(term in title for term in tech_terms)

def is_fresher_friendly(title, emp_type, exp):
    if not title: return False
    title = title.lower()
    emp_type = (emp_type or "").lower()
    exp = (exp or "").lower()
    
    terms = ["intern", "student", "graduate", "fresher", "junior", "associate", "new grad", "university", "early career"]
    return any(term in title or term in emp_type or term in exp for term in terms)

async def main():
    print("Initializing Database...")
    init_db()

    sources_cfg = config.load("sources.yaml") or {}
    lever_companies = sources_cfg.get("lever", ["paytm", "meesho", "cred"])
    gh_companies = sources_cfg.get("greenhouse", ["phonepe", "databricks", "mongodb", "postman"])

    sources = [
        LeverSource(companies=lever_companies),
        GreenhouseSource(companies=gh_companies)
    ]

    stats = defaultdict(lambda: {"raw": 0, "new": 0, "dup": 0, "india": 0, "tech": 0, "fresher": 0})
    all_new_jobs = []

    print("\n--- P6 AUDIT ---")
    async with aiohttp.ClientSession() as session:
        for source in sources:
            print(f"Fetching from {source.name}...")
            jobs = await source.fetch_jobs(session)
            
            for job in jobs:
                company = job.company
                ats = source.name
                key = f"{company}|{ats}"
                stats[key]["raw"] += 1

            # deduplicate
            unique_jobs = remove_duplicates(jobs)
            new_jobs = get_new_jobs(unique_jobs)
            
            for job in jobs:
                company = job.company
                ats = source.name
                key = f"{company}|{ats}"
                
                # Check if it's new
                is_new = any(nj.url == job.url for nj in new_jobs)
                if is_new:
                    stats[key]["new"] += 1
                    all_new_jobs.append(job)
                    if is_india_remote(job.location): stats[key]["india"] += 1
                    if is_technical(job.title): stats[key]["tech"] += 1
                    if is_fresher_friendly(job.title, job.employment_type, job.experience): stats[key]["fresher"] += 1
                else:
                    stats[key]["dup"] += 1
            
            if new_jobs:
                save_jobs(new_jobs)

    print("\nSOURCE RESULTS")
    print("| Company | ATS | Raw | New | Duplicate | India/Remote | Technical | Fresher/0–2 YOE |")
    print("| ------- | --- | --: | --: | --------: | -----------: | --------: | --------------: |")
    for key, data in sorted(stats.items()):
        company, ats = key.split("|")
        print(f"| {company} | {ats} | {data['raw']} | {data['new']} | {data['dup']} | {data['india']} | {data['tech']} | {data['fresher']} |")

    print("\nScoring new jobs with P4 Scorer...")
    scorer = JobScorer()
    scored_jobs = []
    
    # We will score just the new jobs to see their pre-AI rank
    for job in all_new_jobs:
        job = scorer.score(job)
        scored_jobs.append(job)

    # Sort by pre_ai_rank descending
    scored_jobs.sort(key=lambda x: x.pre_ai_rank, reverse=True)
    
    print("\nTOP 20 NEW JOBS")
    print("Rank | Job ID | Title | Company | Location | P4 Score | Category | Application URL")
    # For Job ID we'll just show N/A since it's an auto-increment after DB insert. Let's fetch from DB to get ID if needed, 
    # but we can just show "NEW" or we can retrieve it. I'll just print 1..20
    for i, job in enumerate(scored_jobs[:20]):
        print(f"{i+1} | NEW | {job.title} | {job.company} | {job.location} | {job.pre_ai_rank} | {job.job_category} | {job.url}")

if __name__ == "__main__":
    asyncio.run(main())

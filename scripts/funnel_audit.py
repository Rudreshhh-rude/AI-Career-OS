import asyncio
import os
from app.config.manager import config
from app.sources.manager import SourceManager
from app.enrichment.job_parser import JobParser
from app.ranking.matcher import JobMatcher
from app.ranking.scorer import JobScorer
from app.ai.analyzer import JobAnalyzer
import aiohttp

async def run_funnel_audit():
    print("Running pipeline funnel audit...")
    
    # Fetch jobs
    print("Fetching jobs (this might take a minute)...")
    source_manager = SourceManager()
    async with aiohttp.ClientSession() as session:
        unique_jobs = await source_manager.fetch_all_jobs(session)
    total_fetched = len(unique_jobs)
    print(f"Total fetched: {total_fetched}")
    
    matcher = JobMatcher()
    scorer = JobScorer()
    parser = JobParser()
    
    # 1. Non-technical jobs removed
    tech_jobs = []
    non_tech_count = 0
    for job in unique_jobs:
        if matcher.keep(job):
            tech_jobs.append(job)
        else:
            non_tech_count += 1
            
    print(f"-> Non-technical or explicitly rejected jobs removed: {non_tech_count}")
    print(f"-> Jobs passing tech matcher: {len(tech_jobs)}")
    
    # 2. Invalid descriptions removed
    print("Enriching descriptions to check for JS errors...")
    async with aiohttp.ClientSession() as session:
        enriched_jobs = []
        for job in tech_jobs:
            job = await parser.enrich(session, job)
            enriched_jobs.append(job)
            
    valid_jobs = []
    invalid_count = 0
    for job in enriched_jobs:
        if getattr(job, "is_valid", True) is False:
            invalid_count += 1
        else:
            valid_jobs.append(job)
            
    print(f"-> Invalid descriptions removed: {invalid_count}")
    print(f"-> Valid jobs remaining: {len(valid_jobs)}")
    
    # 3. Score and Senior/ineligible removed
    scored_jobs = []
    for job in valid_jobs:
        scored = scorer.score(job)
        scored_jobs.append(scored)
        
    relevant_jobs = [j for j in scored_jobs if j.pre_ai_rank > 0]
    senior_ineligible_count = len(valid_jobs) - len(relevant_jobs)
    
    print(f"-> Senior/ineligible jobs removed (pre_ai_rank <= 0): {senior_ineligible_count}")
    print(f"-> Relevant jobs (Pre-AI pool): {len(relevant_jobs)}")
    
    # Sort for Pre-AI selection
    relevant_jobs.sort(key=lambda x: (x.pre_ai_rank, x.quality_score), reverse=True)
    
    settings_data = config.load("settings.yaml") or {}
    max_analyze = settings_data.get("thresholds", {}).get("max_jobs_per_run", 10)
    pre_ai_selected = relevant_jobs[:max_analyze]
    
    print(f"-> Pre-AI selected: {len(pre_ai_selected)}")
    
    print("\n--- TOP 20 PRE-AI CANDIDATES ---")
    for i, job in enumerate(relevant_jobs[:20]):
        print(f"{i+1}. {job.title} @ {job.company}")
        print(f"   Source: {job.source}")
        print(f"   Startup: {getattr(job, 'is_startup', False)}")
        print(f"   Pre-AI Rank: {job.pre_ai_rank} | Quality Score: {job.quality_score}")
        print(f"   URL: {job.url}")
        desc = getattr(job, "description", "")
        if isinstance(desc, str):
            print(f"   Description Snippet: {desc[:100].replace(chr(10), ' ')}...")
        print()

if __name__ == "__main__":
    asyncio.run(run_funnel_audit())

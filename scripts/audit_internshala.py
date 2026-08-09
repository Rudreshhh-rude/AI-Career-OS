import asyncio
import aiohttp
from collections import Counter

from app.config.validator import ConfigurationValidator
from app.sources.internshala import InternshalaSource
from app.utils.db_handler import init_db, remove_duplicates, get_new_jobs, save_jobs
from app.ranking.scorer import JobScorer
from app.utils.logger import logger
import logging

async def run_audit():
    # Adjust logger for concise output
    logger.setLevel(logging.INFO)

    validator = ConfigurationValidator()
    validator.validate()
    init_db()

    source = InternshalaSource()
    scorer = JobScorer()

    async with aiohttp.ClientSession() as session:
        print("Fetching jobs from Internshala...")
        jobs = await source.fetch_jobs(session)
        discovered = len(jobs)
        print(f"Discovered: {discovered}")

        if discovered == 0:
            print("No jobs found. Blocking issue suspected.")
            return

        unique_jobs = remove_duplicates(jobs)
        duplicates_removed = discovered - len(unique_jobs)
        print(f"Deduplicated (Internal): {duplicates_removed}")

        new_jobs = get_new_jobs(unique_jobs)
        duplicates_db = len(unique_jobs) - len(new_jobs)
        print(f"Deduplicated (Database): {duplicates_db}")
        print(f"Total Duplicates: {duplicates_removed + duplicates_db}")
        print(f"New Jobs to insert: {len(new_jobs)}")

        # Score new jobs using P4 scorer
        for job in new_jobs:
            job.pre_ai_rank = scorer.score(job).pre_ai_rank

        # Sort by P4 score
        new_jobs.sort(key=lambda x: getattr(x, 'pre_ai_rank', 0), reverse=True)

        print("\n--- Category Distribution ---")
        # In actual pipeline, JobAnalyzer does category. For audit, we'll do a simple heuristic
        cat_dist = Counter()
        for job in new_jobs:
            t = job.title.lower()
            if 'ai' in t or 'machine learning' in t or 'data' in t or 'nlp' in t:
                cat_dist['AI/ML/Data'] += 1
            elif 'software' in t or 'developer' in t or 'backend' in t or 'full stack' in t:
                cat_dist['Software Engineering'] += 1
            elif 'embedded' in t or 'electronics' in t or 'firmware' in t or 'iot' in t or 'vlsi' in t:
                cat_dist['ECE/Embedded'] += 1
            else:
                cat_dist['Other Technical/Unknown'] += 1
                
        for k, v in cat_dist.items():
            print(f"{k}: {v}")
            
        print(f"\n--- Top 20 Internshala Jobs by P4 Score ---")
        for i, job in enumerate(new_jobs[:20], 1):
            salary_str = job.salary.encode('ascii', 'ignore').decode('ascii') if job.salary else ""
            print(f"{i}. [Score: {getattr(job, 'pre_ai_rank', 0)}] {job.title} at {job.company} ({job.location}) - Type: {job.employment_type} - Salary: {salary_str}")

        print(f"\nInserting {len(new_jobs)} jobs into the database...")
        save_jobs(new_jobs)
        print("Audit complete.")

if __name__ == "__main__":
    asyncio.run(run_audit())

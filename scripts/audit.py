import asyncio
import aiohttp
import os
import sys

# Ensure the root directory is in the path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.sources.manager import SourceManager
from app.utils.async_tools import run_parallel
from app.utils.db_handler import remove_duplicates
from app.enrichment.job_parser import JobParser
from app.ranking.matcher import JobMatcher
from app.ranking.scorer import JobScorer
from app.utils.text import normalize_company_name
from app.config.manager import config

async def main():
    source_manager = SourceManager()
    parser = JobParser()
    matcher = JobMatcher()
    scorer = JobScorer()

    network_cfg = config.load("network.yaml") or {}
    timeout_seconds = network_cfg.get("network", {}).get("timeout_seconds", 20)
    timeout = aiohttp.ClientTimeout(total=timeout_seconds)

    async with aiohttp.ClientSession(timeout=timeout) as session:
        print("Fetching jobs...")
        jobs = await source_manager.fetch_all_jobs(session)
        print(f"Fetched {len(jobs)} jobs.")

        startups_cfg = config.load("startups.yaml") or {}
        startup_list = [normalize_company_name(s.get("company", "")) for s in startups_cfg.get("startups", [])]
        
        for job in jobs:
            if "yc" in job.source.lower() or normalize_company_name(job.company) in startup_list:
                job.is_startup = True

        unique_jobs = remove_duplicates(jobs)
        print(f"Unique jobs: {len(unique_jobs)}")

        filtered_jobs = [job for job in unique_jobs if matcher.keep(job)]
        print(f"Relevant jobs: {len(filtered_jobs)}")

        print("Enriching descriptions...")
        tasks = [parser.enrich(session, job) for job in filtered_jobs]
        enriched_jobs = await run_parallel(tasks)

        scored_jobs = [scorer.score(job) for job in enriched_jobs]
        scored_jobs.sort(key=lambda x: getattr(x, 'pre_ai_rank', 0), reverse=True)

        with open("audit_results.md", "w", encoding="utf-8") as f:
            f.write("# Job Pipeline Audit\n\n")
            f.write("## Top 10 Selected for AI (Simulated)\n\n")
            for i, job in enumerate(scored_jobs[:10], 1):
                f.write(f"### {i}. {job.title} @ {job.company}\n")
                f.write(f"- Source: {job.source}\n")
                f.write(f"- URL: {job.url}\n")
                f.write(f"- Startup: {getattr(job, 'is_startup', False)}\n")
                f.write(f"- Pre-AI Rank: {getattr(job, 'pre_ai_rank', 0)}\n")
                f.write(f"- Quality Score: {getattr(job, 'quality_score', 0)}\n")
                f.write(f"- Title Type: {getattr(job, 'title_type', 'Unknown')}\n")
                f.write(f"- Experience: {getattr(job, 'exp_level', 'Unknown')}\n")
                f.write("\n")

            f.write("## 10 Jobs Analyzed by AI in Last Run (from DB)\n\n")
            import sqlite3
            try:
                conn = sqlite3.connect("data/jobs.db")
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT title, company, match_score, eligible_2028, fresher_friendly, 
                           missing_skills, ai_reason, url, created_at 
                    FROM jobs 
                    ORDER BY id DESC LIMIT 10
                """)
                for row in cursor.fetchall():
                    title, company, match, e2028, fresher, missing, reason, url, created = row
                    f.write(f"### {title} @ {company}\n")
                    f.write(f"- Match Score: {match}\n")
                    # Note: priority_score and ai_provider are not in DB schema, so omitted from DB fetch. 
                    f.write(f"- Eligible 2028: {e2028}\n")
                    f.write(f"- Fresher Friendly: {fresher}\n")
                    f.write(f"- Missing Skills: {missing}\n")
                    f.write(f"- Reason: {reason}\n")
                    f.write(f"- URL: {url}\n\n")
            except Exception as e:
                f.write(f"Error reading DB: {e}\n\n")

            f.write("## Remaining 90+ Relevant Jobs\n\n")
            f.write("| Rank | Title | Company | Pre-AI | Quality | Source |\n")
            f.write("|---|---|---|---|---|---|\n")
            for i, job in enumerate(scored_jobs[10:], 11):
                f.write(f"| {i} | {job.title[:40]} | {job.company[:20]} | {getattr(job, 'pre_ai_rank', 0)} | {getattr(job, 'quality_score', 0)} | {job.source.split(' (')[0]} |\n")

if __name__ == "__main__":
    asyncio.run(main())

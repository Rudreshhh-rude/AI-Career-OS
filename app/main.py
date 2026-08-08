import asyncio
import aiohttp

from app.sources.manager import SourceManager
from app.utils.async_tools import run_parallel

from app.utils.db_handler import (
    init_db,
    remove_duplicates,
    get_new_jobs,
    save_jobs,
    archive_old_jobs
)

from app.enrichment.job_parser import JobParser

from app.ranking.matcher import JobMatcher
from app.ranking.scorer import JobScorer

from app.ai.analyzer import JobAnalyzer
from app.resume.generator import AssetGenerator
from app.enrichment.company import CompanyIntelligenceManager
from app.ranking.priority import PriorityCalculator
import os

from app.config.manager import config
from app.notifier import notify
from collections import Counter


# Removed format_message as it was moved to notifier.py


async def run_pipeline():

    from app.config.validator import ConfigurationValidator
    from app.utils.logger import logger
    
    validator = ConfigurationValidator()
    validator.validate()

    init_db()
    
    settings_data = config.load("settings.yaml") or {}
    archive_days = settings_data.get("cache", {}).get("job_archive_days", 30)
    archive_count = archive_old_jobs(days=archive_days)
    if archive_count > 0:
        logger.info(f"Archived {archive_count} old jobs.")
        
    profile = config.load("profile.yaml") or {}
    notif_mode = profile.get("notifications", {}).get("mode", "digest")

    source_manager = SourceManager()
    parser = JobParser()
    matcher = JobMatcher()
    scorer = JobScorer()
    analyzer = JobAnalyzer()
    generator = AssetGenerator()
    company_intel = CompanyIntelligenceManager()
    priority_calc = PriorityCalculator()

    network_cfg = config.load("network.yaml") or {}
    timeout_seconds = network_cfg.get("network", {}).get("timeout_seconds", 20)
    timeout = aiohttp.ClientTimeout(total=timeout_seconds)

    async with aiohttp.ClientSession(timeout=timeout) as session:

        # 1. Fetch jobs
        jobs = await source_manager.fetch_all_jobs(session)
        fetched_count = len(jobs)
        
        # Calculate is_startup early for metrics
        from app.utils.text import normalize_company_name
        startups_cfg = config.load("startups.yaml") or {}
        startup_list = [normalize_company_name(s.get("company", "")) for s in startups_cfg.get("startups", [])]
        
        for job in jobs:
            if "yc" in job.source.lower() or normalize_company_name(job.company) in startup_list:
                job.is_startup = True
                
        source_counts = Counter(j.source.split(" (")[0] for j in jobs)
        
        startup_discovered = len([j for j in jobs if j.is_startup])

        # 2. Remove duplicates
        unique_jobs = remove_duplicates(jobs)
        logger.info(f"Total unique jobs: {len(unique_jobs)}")

        # 3. Basic filtering
        filtered_jobs = [job for job in unique_jobs if matcher.keep(job)]
        logger.info(f"Relevant jobs fetched: {len(filtered_jobs)}")

        # 4. Only unseen jobs
        new_jobs = get_new_jobs(filtered_jobs)
        logger.info(f"New jobs detected: {len(new_jobs)}")

        from app.utils.db_handler import get_pending_jobs
        pending_jobs = get_pending_jobs()
        logger.info(f"Pending backlog jobs retrieved: {len(pending_jobs)}")
        
        if not new_jobs and not pending_jobs:
            logger.info("No new or pending jobs.")
            return

        # 5. Enrich descriptions for NEW jobs only
        logger.info(f"Scraping {len(new_jobs)} new jobs concurrently...")
        tasks = [parser.enrich(session, job) for job in new_jobs]
        enriched_new_jobs = await run_parallel(tasks)
        
        # Filter invalid descriptions
        enriched_new_jobs = [j for j in enriched_new_jobs if j.description and j.description != "INVALID_DESCRIPTION"]
        
        # Combine with pending jobs that already have descriptions
        all_jobs_ready = enriched_new_jobs + pending_jobs

        # 6. Rule based scoring & pre-AI ranking
        scored_jobs = [scorer.score(job) for job in all_jobs_ready]
        scored_jobs.sort(key=lambda x: getattr(x, 'pre_ai_rank', 0), reverse=True)

        logger.info("="*30)
        logger.info("PRE-AI TOP CANDIDATES")
        logger.info("="*30)
        for i, job in enumerate(scored_jobs[:30], 1):
            title = (job.title[:25] + '...') if len(job.title) > 25 else job.title
            company = (job.company[:12] + '...') if len(job.company) > 15 else job.company
            rank = getattr(job, 'pre_ai_rank', 0)
            logger.info(f"{i}. {title:<25} {company:<15} Rank: {rank}")
        logger.info("="*30)

        # 7. Send only best jobs to AI analysis
        max_jobs = settings_data.get("ai", {}).get("max_jobs_per_run", 25)
        top_jobs = scored_jobs[:max_jobs]
        backlog_jobs = scored_jobs[max_jobs:]  # Jobs not selected for AI this run

        # 7a. Save backlog as pending so future runs can pick them up
        # (Only jobs not already in DB — we persist with ai_analysis_status='pending')
        if backlog_jobs:
            backlog_to_save = [j for j in backlog_jobs if j.description and j.description != "INVALID_DESCRIPTION"]
            if backlog_to_save:
                logger.info(f"Saving {len(backlog_to_save)} backlog jobs as pending for future runs...")
                save_jobs(backlog_to_save)

        analyzed_jobs = []
        max_concurrent = settings_data.get("ai", {}).get("max_concurrent_ai_requests", 3)
        semaphore = asyncio.Semaphore(max_concurrent)

        async def process_job(job):
            async with semaphore:
                logger.info(f"Gathering Intelligence for: {job.title} at {job.company}")
                
                # company_intel and generator are synchronous, use to_thread to prevent blocking
                job.company_intelligence = await asyncio.to_thread(company_intel.get_intelligence, job)
                job = await analyzer.analyze(job)
                
                job.priority_score = await asyncio.to_thread(priority_calc.calculate, job)
                
                logger.info(f"Priority Score: {job.priority_score}. Tier: {getattr(job, 'recommendation_tier', 'Unknown')}. Generating assets if applicable...")
                job.assets = await asyncio.to_thread(generator.generate_all, job)
                
                if job.assets:
                    safe_title = "".join(c if c.isalnum() or c.isspace() else "_" for c in job.title).replace(" ", "_")
                    safe_company = "".join(c if c.isalnum() or c.isspace() else "_" for c in job.company).replace(" ", "_")
                    dir_path = f"data/applications/{safe_company}_{safe_title}"
                    os.makedirs(dir_path, exist_ok=True)
                    
                    for asset_name, content in job.assets.items():
                        filename = f"{asset_name}.md" if not asset_name.endswith(".md") else asset_name
                        with open(f"{dir_path}/{filename}", "w", encoding="utf-8") as f:
                            f.write(content)
                    logger.info(f"Saved Application Brief to {dir_path}/")
                    
                return job

        if top_jobs:
            logger.info(f"Analyzing {len(top_jobs)} jobs with AI (max {max_concurrent} concurrent requests)...")
            tasks = [process_job(job) for job in top_jobs]
            analyzed_jobs = await asyncio.gather(*tasks)

        # 8. Save analyzed jobs (excluding rate limited/failed so they can be retried as pending)
        jobs_to_save = [j for j in analyzed_jobs if getattr(j, 'ai_analysis_status', 'pending') == 'success']
        save_jobs(jobs_to_save)

        # 9. Discord notification
        if analyzed_jobs:
            final_jobs = []
            ai_success_jobs = []
            rate_limited_count = 0
            ai_failed_count = 0
            description_failed_count = 0
            
            logger.info("="*30)
            logger.info("FINAL GATE REJECTIONS")
            logger.info("="*30)
            
            for job in analyzed_jobs:
                status = getattr(job, 'ai_analysis_status', 'pending')
                if status == 'rate_limited':
                    rate_limited_count += 1
                    continue
                elif status == 'failed':
                    ai_failed_count += 1
                    continue
                elif status == 'description_failed':
                    description_failed_count += 1
                    continue
                    
                ai_success_jobs.append(job)
                
                # Check eligibility via recommendation tiers
                tier = getattr(job, "recommendation_tier", "Unknown")
                
                if tier in ["Strong", "Good", "Possible"]:
                    final_jobs.append(job)
                else:
                    logger.info(f"Rejected {job.company} - {job.title}: Tier is {tier}. Reason: {job.ai_reason}")
                    
            logger.info(f"Jobs passing final Discord gate: {len(final_jobs)}")
            logger.info(f"Jobs rate limited by AI: {rate_limited_count}")
            
            if final_jobs or ai_success_jobs or rate_limited_count > 0:
                await notify(
                    scanned_count=fetched_count,
                    relevant_count=len(filtered_jobs),
                    ai_success_jobs=ai_success_jobs,
                    final_jobs=final_jobs,
                    rate_limited_count=rate_limited_count,
                    ai_failed_count=ai_failed_count,
                    mode=notif_mode,
                    backlog_count=len(backlog_jobs)
                )
            
        # 10. Metrics
        logger.info("="*30)
        logger.info("      PIPELINE METRICS")
        logger.info("="*30)
        
        startup_relevant = len([j for j in filtered_jobs if getattr(j, 'is_startup', False)])
        startup_selected = len([j for j in top_jobs if getattr(j, 'is_startup', False)])
        startup_passed = len([j for j in final_jobs if getattr(j, 'is_startup', False)])
        
        logger.info("Sources:")
        for s, c in source_counts.items():
            logger.info(f"  {s}: {c}")
            
        logger.info("-" * 30)
        logger.info("Startup Funnel:")
        logger.info(f"  Discovered: {startup_discovered}")
        logger.info(f"  Passed Filters: {startup_relevant}")
        logger.info(f"  Selected for AI: {startup_selected}")
        logger.info(f"  Passed Final Gate: {startup_passed}")
        
        logger.info("-" * 30)
        logger.info(f"Total Fetched: {fetched_count}")
        logger.info(f"Duplicates Removed: {fetched_count - len(unique_jobs)}")
        logger.info(f"Relevant (after filters): {len(filtered_jobs)}")
        logger.info(f"New Jobs Processed: {len(new_jobs)}")
        logger.info(f"Selected for AI Analysis (limit {max_jobs}): {len(top_jobs)}")
        logger.info(f"Saved as Pending Backlog: {len(backlog_jobs)}")
        logger.info(f"AI Analyzed Successfully: {len(ai_success_jobs)}")
        
        gemini_count = len([j for j in ai_success_jobs if getattr(j, 'ai_provider', '') == 'gemini'])
        groq_count = len([j for j in ai_success_jobs if getattr(j, 'ai_provider', '') == 'groq'])
        if ai_success_jobs:
            logger.info(f"  - via Gemini: {gemini_count}")
            logger.info(f"  - via Groq: {groq_count}")
            
        logger.info(f"AI Rate Limited: {rate_limited_count}")
        logger.info(f"AI Failed: {ai_failed_count}")
        logger.info(f"Scraping/Description Failed: {description_failed_count}")

        # Tier breakdown
        tier_counts = Counter(getattr(j, 'recommendation_tier', 'Unknown') for j in ai_success_jobs)
        logger.info("-" * 30)
        logger.info("AI Tier Breakdown:")
        for t in ["Strong", "Good", "Possible", "Reject", "Unknown"]:
            if tier_counts.get(t, 0) > 0:
                logger.info(f"  {t}: {tier_counts[t]}")

        # Category breakdown
        india_jobs = [j for j in final_jobs if getattr(j, 'india_eligible', False)]
        remote_jobs = [j for j in final_jobs if 'remote' in getattr(j, 'location_type', '').lower() or getattr(j, 'work_mode', '').lower() == 'remote']
        research_jobs = [j for j in final_jobs if 'research' in getattr(j, 'job_category', '').lower()]
        ai_ml_jobs = [j for j in final_jobs if 'ai' in getattr(j, 'job_category', '').lower() or 'ml' in getattr(j, 'job_category', '').lower()]
        swe_jobs = [j for j in final_jobs if 'software' in getattr(j, 'job_category', '').lower() or 'intern' in getattr(j, 'job_category', '').lower()]
        hw_jobs = [j for j in final_jobs if 'hardware' in getattr(j, 'job_category', '').lower() or 'embedded' in getattr(j, 'job_category', '').lower()]

        logger.info("-" * 30)
        logger.info("Opportunity Categories (Passed Gate):")
        logger.info(f"  India: {len(india_jobs)}")
        logger.info(f"  Remote: {len(remote_jobs)}")
        logger.info(f"  Startups: {startup_passed}")
        logger.info(f"  Research: {len(research_jobs)}")
        logger.info(f"  AI/ML: {len(ai_ml_jobs)}")
        logger.info(f"  SWE: {len(swe_jobs)}")
        logger.info(f"  ECE/Embedded: {len(hw_jobs)}")

        apps_generated = len([j for j in analyzed_jobs if getattr(j, 'assets', None)])
        logger.info(f"Application Briefs Ready: {apps_generated}")
        
        logger.info("="*30)
        logger.info("TOP JOBS REPORT")
        logger.info(f"{'Title':<30} | {'Company':<15} | {'Tier':<8} | {'Match':<5} | {'2028?':<5} | {'Priority':<8} | {'Reason'}")
        logger.info("-" * 110)
        for job in sorted(analyzed_jobs, key=lambda x: getattr(x, 'priority_score', 0), reverse=True)[:10]:
            title = (job.title[:27] + '...') if len(job.title) > 30 else job.title
            company = (job.company[:12] + '...') if len(job.company) > 15 else job.company
            match = getattr(job, 'match_score', 0)
            tier = getattr(job, 'recommendation_tier', 'Unknown')[:8]
            e2028 = "Yes" if getattr(job, 'eligible_2028', False) else "No"
            pri = getattr(job, 'priority_score', 0)
            reason = (getattr(job, 'ai_reason', '')[:40] + '...') if len(getattr(job, 'ai_reason', '')) > 40 else getattr(job, 'ai_reason', '')
            logger.info(f"{title:<30} | {company:<15} | {tier:<8} | {match:<5} | {e2028:<5} | {pri:<8} | {reason}")
        logger.info("="*30)

if __name__ == "__main__":
    asyncio.run(run_pipeline())
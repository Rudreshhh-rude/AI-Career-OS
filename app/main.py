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
        
        # PRE-AI SCORING & CLASSIFICATION
        enriched_new_jobs = [scorer.score(job) for job in enriched_new_jobs]
        
        # 6a. DISCOVERY PERSISTENCE (Discovery-First Architecture)
        if enriched_new_jobs:
            for j in enriched_new_jobs:
                j.ai_analysis_status = 'pending'
            logger.info(f"Persisting {len(enriched_new_jobs)} new jobs to backlog...")
            save_jobs(enriched_new_jobs)
            
            # 6b. DISCOVERY NOTIFICATIONS
            from app.notifier import notify_discovery_india, notify_discovery_foreign
            india_jobs = [j for j in enriched_new_jobs if getattr(j, 'india_eligible', False)]
            foreign_jobs = [j for j in enriched_new_jobs if not getattr(j, 'india_eligible', False)]
            
            if notif_mode != "digest":
                await notify_discovery_india(india_jobs)
                await notify_discovery_foreign(foreign_jobs)

        # 7. AI BATCHING
        from app.utils.db_handler import get_pending_jobs
        all_pending_jobs = get_pending_jobs()
        logger.info(f"Total pending jobs available for AI: {len(all_pending_jobs)}")

        # Calculate metrics early so we always report them even if AI exits
        from app.notifier import notify_daily_discovery_report
        india_count = len([j for j in enriched_new_jobs if getattr(j, 'india_eligible', False)])
        remote_india_count = len([j for j in enriched_new_jobs if getattr(j, 'location_type', '') == 'Remote-India'])
        remote_global = len([j for j in enriched_new_jobs if getattr(j, 'location_type', '') == 'Remote-Global'])
        us_count = len([j for j in enriched_new_jobs if getattr(j, 'location_type', '') == 'US'])
        europe_count = len([j for j in enriched_new_jobs if getattr(j, 'location_type', '') == 'Europe'])
        other_foreign = len([j for j in enriched_new_jobs if getattr(j, 'location_type', '') == 'Other'])

        ai_ml_count = len([j for j in enriched_new_jobs if 'AI/ML' in getattr(j, 'job_category', '')])
        swe_count = len([j for j in enriched_new_jobs if 'SWE' in getattr(j, 'job_category', '')])
        research_count = len([j for j in enriched_new_jobs if 'Research' in getattr(j, 'job_category', '')])
        embedded_count = len([j for j in enriched_new_jobs if 'Embedded/ECE' in getattr(j, 'job_category', '')])
        internship_count = len([j for j in enriched_new_jobs if 'Internship' in getattr(j, 'job_category', '')])

        ai_success_jobs = []
        final_jobs = []
        analyzed_jobs = []
        rate_limited_count = 0
        ai_failed_count = 0
        description_failed_count = 0

        max_jobs = settings_data.get("ai", {}).get("max_jobs_per_run", 25)

        if all_pending_jobs:
            from datetime import datetime, timedelta
            
            scored_jobs = [scorer.score(job) for job in all_pending_jobs]
            
            now = datetime.utcnow()
            recent_jobs = []
            older_jobs = []
            
            for job in scored_jobs:
                if job.created_at:
                    try:
                        job_time = datetime.strptime(job.created_at, "%Y-%m-%d %H:%M:%S")
                        if now - job_time <= timedelta(hours=24):
                            recent_jobs.append(job)
                        else:
                            older_jobs.append(job)
                    except Exception:
                        older_jobs.append(job)
                else:
                    older_jobs.append(job)
                    
            recent_jobs.sort(key=lambda x: getattr(x, 'pre_ai_rank', 0), reverse=True)
            older_jobs.sort(key=lambda x: getattr(x, 'pre_ai_rank', 0), reverse=True)
            
            combined_jobs = recent_jobs + older_jobs

            logger.info("="*30)
            logger.info(f"PRE-AI TOP CANDIDATES (FRESH-FIRST)")
            logger.info(f"Recent: {len(recent_jobs)}, Older: {len(older_jobs)}")
            logger.info("="*30)
            for i, job in enumerate(combined_jobs[:30], 1):
                title = (job.title[:25] + '...') if len(job.title) > 25 else job.title
                company = (job.company[:12] + '...') if len(job.company) > 15 else job.company
                rank = getattr(job, 'pre_ai_rank', 0)
                fresh = "[NEW]" if job in recent_jobs else "[OLD]"
                logger.info(f"{i}. {fresh} {title:<25} {company:<15} Rank: {rank}")
            logger.info("="*30)

            top_jobs = combined_jobs[:max_jobs]
            backlog_jobs = combined_jobs[max_jobs:]
            
            analyzed_jobs = []
            
            if top_jobs:
                logger.info(f"Analyzing {len(top_jobs)} jobs with AI (Sequential Processing)...")
                for job in top_jobs:
                    logger.info(f"Gathering Intelligence for: {job.title} at {job.company}")
                    job.company_intelligence = await company_intel.get_intelligence(job)
                    job = await analyzer.analyze(job)
                    job.priority_score = await asyncio.to_thread(priority_calc.calculate, job)
                    
                    tier = getattr(job, 'recommendation_tier', 'Unknown')
                    if tier in ["Strong", "Good"]:
                        logger.info(f"Priority Score: {job.priority_score}. Tier: {tier}. Generating assets...")
                        job.assets = await generator.generate_all(job)
                        
                        if job.assets:
                            safe_title = "".join(c if c.isalnum() or c.isspace() else "_" for c in job.title).replace(" ", "_")
                            safe_company = "".join(c if c.isalnum() or c.isspace() else "_" for c in job.company).replace(" ", "_")
                            dir_path = f"data/applications/{safe_company}_{safe_title}"
                            os.makedirs(dir_path, exist_ok=True)
                            for asset_name, content in job.assets.items():
                                if asset_name == "placeholder_error": continue
                                filename = f"{asset_name}.md" if not asset_name.endswith(".md") else asset_name
                                with open(f"{dir_path}/{filename}", "w", encoding="utf-8") as f:
                                    f.write(str(content))
                            logger.info(f"Saved Application Brief to {dir_path}/")
                    
                    analyzed_jobs.append(job)

            # 8. Save analyzed jobs (only those that actually succeeded so failures stay pending)
            jobs_to_save = [j for j in analyzed_jobs if getattr(j, 'ai_analysis_status', 'pending') == 'success']
            save_jobs(jobs_to_save)

            # 9. Discord notification
            if analyzed_jobs:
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
                    tier = getattr(job, "recommendation_tier", "Unknown")
                    if tier in ["Strong", "Good", "Possible", "Reject"]:
                        final_jobs.append(job)
                    else:
                        logger.info(f"Rejected {job.company} - {job.title}: Tier is {tier}. Reason: {job.ai_reason}")
                        
                logger.info(f"Jobs passing final Discord gate: {len(final_jobs)}")
                logger.info(f"Jobs rate limited by AI: {rate_limited_count}")
                
                from app.notifier import notify_ai_analyzed, notify_resume_batch
                await notify_ai_analyzed(final_jobs)
                
                # Send batch resume/application brief notifications
                jobs_with_assets = [j for j in analyzed_jobs if getattr(j, 'assets', None)]
                await notify_resume_batch(jobs_with_assets)
        else:
            logger.info("No pending jobs for AI analysis.")
            top_jobs = []
            backlog_jobs = []

        await notify_daily_discovery_report(
            scanned=fetched_count,
            deduplicated=len(unique_jobs),
            relevant=len(filtered_jobs),
            persisted=len(enriched_new_jobs),
            ai_analyzed=len(ai_success_jobs),
            pending_ai=len(all_pending_jobs) - len(ai_success_jobs) + rate_limited_count + ai_failed_count,
            india=india_count,
            remote_india=remote_india_count,
            remote_global=remote_global,
            us=us_count,
            europe=europe_count,
            other=other_foreign,
            ai_ml=ai_ml_count,
            swe=swe_count,
            research=research_count,
            embedded=embedded_count,
            startup=startup_discovered,
            internship=internship_count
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
        logger.info("="*30)

        # 11. Optional Google Sheets Sync (Post-Discovery Pipeline Only)
        try:
            from app.sync_sheets import sync_sheets_from_pipeline
            await sync_sheets_from_pipeline()
        except Exception as e:
            logger.warning(f"Google Sheets post-pipeline sync failed: {e}")

if __name__ == "__main__":
    asyncio.run(run_pipeline())
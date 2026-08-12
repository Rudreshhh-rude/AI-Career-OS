# AI Career OS — System Map & Component Matrix

## System Flow Architecture Diagram

```text
               ┌───────────────────────────────────────────────────────────┐
               │                    DISCOVERY SOURCES                      │
               │ Ashby, Greenhouse, Lever, YC, Unstop, GFG, Internshala... │
               └─────────────────────────────┬─────────────────────────────┘
                                             │
                                             ▼
               ┌───────────────────────────────────────────────────────────┐
               │                    URL NORMALIZATION                      │
               │    app/utils/text.py (clean_url, normalize_title)         │
               └─────────────────────────────┬─────────────────────────────┘
                                             │
                                             ▼
               ┌───────────────────────────────────────────────────────────┐
               │                      DEDUPLICATION                        │
               │    app/utils/db_handler.py (remove_duplicates, get_new)   │
               └─────────────────────────────┬─────────────────────────────┘
                                             │
                                             ▼
               ┌───────────────────────────────────────────────────────────┐
               │                    RELEVANCE MATCHER                      │
               │    app/ranking/matcher.py & app/ranking/eligibility.py    │
               └─────────────────────────────┬─────────────────────────────┘
                                             │
                                             ▼
               ┌───────────────────────────────────────────────────────────┐
               │                   PRE-AI SCORER & CLASS                   │
               │    app/ranking/scorer.py (score, classify_category)       │
               └─────────────────────────────┬─────────────────────────────┘
                                             │
                                             ▼
               ┌───────────────────────────────────────────────────────────┐
               │                    SQLITE DATABASE (WAL)                  │
               │    data/jobs.db (save_jobs, ai_analysis_status='pending')  │
               └──────────────┬──────────────────────────────┬─────────────┘
                              │                              │
                              ▼                              ▼
               ┌─────────────────────────────┐┌─────────────────────────────┐
               │       DISCORD BOT INTERFACE ││      AI SELECTION & BATCH   │
               │ /jobs-today, /jobs-category ││ ORDER BY created_at DESC... │
               └─────────────────────────────┘└──────────────┬──────────────┘
                                                             │
                                                             ▼
                                              ┌─────────────────────────────┐
                                              │      AI PROVIDER MANAGER    │
                                              │ Gemini 2.5 Flash → Groq     │
                                              └──────────────┬──────────────┘
                                                             │
                                                             ▼
                                              ┌─────────────────────────────┐
                                              │   RESUME & ASSET GENERATOR  │
                                              │ README, cover_letter, email │
                                              └─────────────────────────────┘
```

---

## File to Pipeline Stage Matrix

| Pipeline Stage | Module File Path | Main Function / Method |
| :--- | :--- | :--- |
| **Entry Point** | `run_bot.py` | `main()` |
| **Main Orchestrator** | `app/main.py` | `run_pipeline()` |
| **Discovery Manager** | `app/sources/manager.py` | `SourceManager.fetch_all_jobs()` |
| **Ashby ATS Source** | `app/sources/ashby.py` | `AshbySource.fetch_jobs()` |
| **Greenhouse ATS Source** | `app/sources/greenhouse.py` | `GreenhouseSource.fetch_jobs()` |
| **Lever ATS Source** | `app/sources/lever.py` | `LeverSource.fetch_jobs()` |
| **YC Source** | `app/sources/yc.py` | `YCSource.fetch_jobs()` |
| **Unstop Source** | `app/sources/unstop.py` | `UnstopSource.fetch_jobs()` |
| **GeeksforGeeks Source** | `app/sources/gfg.py` | `GFGSource.fetch_jobs()` |
| **Internshala Source** | `app/sources/internshala.py` | `InternshalaSource.fetch_jobs()` |
| **eLitmus Source** | `app/sources/elitmus.py` | `eLitmusSource.fetch_jobs()` |
| **URL Normalization** | `app/utils/text.py` | `clean_url()`, `normalize_title()`, `normalize_company_name()` |
| **Deduplication** | `app/utils/db_handler.py` | `remove_duplicates()`, `get_new_jobs()` |
| **Relevance Gate** | `app/ranking/matcher.py` | `JobMatcher.keep()` |
| **Eligibility Rules** | `app/ranking/eligibility.py` | `is_explicitly_non_india()`, `is_job_closed()` |
| **Pre-AI Scorer** | `app/ranking/scorer.py` | `JobScorer.score()`, `classify_category()`, `classify_location()` |
| **Description Enrichment** | `app/enrichment/job_parser.py` | `JobParser.enrich()` |
| **SQLite Persistence** | `app/utils/db_handler.py` | `save_jobs()`, `get_connection()` |
| **Discord Bot Base** | `app/discord_bot/bot.py` | `DiscordBot` |
| **Discord Jobs Cog** | `app/discord_bot/cogs/jobs.py` | `jobs_today()`, `jobs_category()`, `job_view()`, `job_assets()` |
| **AI Provider Manager** | `app/ai/providers/manager.py` | `ProviderManager.generate()` |
| **AI Job Analyzer** | `app/ai/analyzer.py` | `JobAnalyzer.analyze_job()` |
| **AI Prompts & Directives** | `app/ai/prompts.py` | `ANALYZE_JOB_PROMPT`, `RESUME_OPTIMIZATION_PROMPT` |
| **Resume Context Manager** | `app/resume/manager.py` | `ResumeManager.get_full_context()` |
| **Application Asset Generator**| `app/resume/generator.py` | `AssetGenerator.generate_all()` |

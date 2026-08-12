# AI Career OS — System Architecture

## Overview
AI Career OS is an autonomous, local-first job intelligence system designed for a 2028 Computer Science & AI candidate. It automatically discovers early-career software engineering, AI/ML, research, and embedded system opportunities across multiple ATS job boards, filters and ranks them deterministically, persists them to SQLite, notifies the user via Discord, and optionally generates tailored application assets using LLMs within a strict daily quota.

A core architectural principle of AI Career OS is **AI Independence**: discovery, normalization, deduplication, pre-AI ranking, category classification, India eligibility filtering, database storage, and Discord queries operate 100% deterministically without relying on AI APIs. AI providers (Gemini, Groq) are invoked exclusively for deeper secondary analysis and asset generation on a small, budget-capped batch of top-ranked jobs.

---

## Complete End-to-End Pipeline

```text
run_bot.py (Discord Bot Entry Point)
  │
  ├──► App Initialization & Event Loop (bot.py)
  │      └──► Cog Registration (jobs.py, pipeline.py, followup.py)
  │
  └──► Scheduled Pipeline Trigger / Command (app/main.py → run_pipeline)
         │
         ├── 1. DISCOVERY: SourceManager.fetch_all_jobs()
         │      ├── Ashby, Greenhouse, Lever ATS API Scraping
         │      └── YC WorkAtAStartup, GeeksforGeeks, Unstop, Internshala, eLitmus
         │
         ├── 2. NORMALIZATION: clean_url() & normalize_company_name()
         │      └── Strips tracking parameters (utm_*, ref, gh_src) and canonicalizes hostnames
         │
         ├── 3. DEDUPLICATION: remove_duplicates()
         │      └── Exact URL matching & (normalize_title, normalize_company_name, location) key deduplication
         │
         ├── 4. RELEVANCE FILTERING: JobMatcher.keep()
         │      ├── Broad keyword scoring for early-career/fresher signals
         │      ├── Explicit closure filtering (is_job_closed)
         │      └── Strict India/Remote-Global eligibility filtering (is_explicitly_non_india)
         │
         ├── 5. DATABASE CHECK: get_new_jobs()
         │      └── Excludes already persisted canonical keys and URLs in SQLite
         │
         ├── 6. ENRICHMENT: JobParser.enrich()
         │      └── Asynchronously fetches full job descriptions for new unseen jobs
         │
         ├── 7. PRE-AI RANKING & CLASSIFICATION: JobScorer.score()
         │      ├── Calculates pre_ai_rank score (-150 to +200)
         │      ├── Assigns job_category (SWE, AI/ML, Research, Embedded/ECE, Internship, New Grad)
         │      └── Assigns location_type (India, Remote-India, Remote-Global, US, Europe, Other)
         │
         ├── 8. PERSISTENCE: save_jobs()
         │      └── Persists new jobs to SQLite (`jobs.db`) with `ai_analysis_status = 'pending'`
         │
         ├── 9. DISCORD NOTIFICATION: notify_discovery_india() / notify_discovery_foreign()
         │      └── Direct SQLite querying via Discord Slash Commands (/jobs-today, /jobs-category)
         │
         ├── 10. AI SELECTION: get_pending_jobs()
         │      └── Selects top batch (ORDER BY created_at DESC, pre_ai_rank DESC LIMIT 25)
         │
         ├── 11. AI ANALYSIS: JobAnalyzer.analyze_job()
         │      └── ProviderManager fallback chain (Gemini 2.5 Flash → Groq Llama3 70B)
         │
         └── 12. RESUME & APPLICATION ASSISTANCE: AssetGenerator.generate_all()
                ├── Placeholder Protection ("John Doe" check → # REAL PROFILE REQUIRED)
                ├── Reject Tier Blocking (Only Strong, Good, Possible generate assets)
                └── Outputs README.md, resume_notes.md, cover_letter.md, cold_email.md
```

---

## Core Execution Components & Responsibilities

| Pipeline Stage | Module File Path | Primary Class / Function | Purpose |
| :--- | :--- | :--- | :--- |
| Entry Point | [run_bot.py](file:///c:/PROJECTS/AI-Career-OS/run_bot.py) | `start_bot()` | Launches Discord bot and background pipeline scheduler. |
| Main Runner | [app/main.py](file:///c:/PROJECTS/AI-Career-OS/app/main.py#L48) | `run_pipeline()` | Orchestrates complete fetch → filter → score → store → analyze cycle. |
| Discovery | [app/sources/manager.py](file:///c:/PROJECTS/AI-Career-OS/app/sources/manager.py#L18) | `SourceManager.fetch_all_jobs()` | Loads and fetches from active job board plugins concurrently. |
| Normalization | [app/utils/text.py](file:///c:/PROJECTS/AI-Career-OS/app/utils/text.py#L35) | `clean_url()`, `normalize_title()` | Canonicalizes URLs, strips tracking, and normalizes title strings. |
| Deduplication | [app/utils/db_handler.py](file:///c:/PROJECTS/AI-Career-OS/app/utils/db_handler.py#L156) | `remove_duplicates()`, `get_new_jobs()` | Deduplicates in-memory batches and checks existing DB records. |
| Relevance Gate | [app/ranking/matcher.py](file:///c:/PROJECTS/AI-Career-OS/app/ranking/matcher.py#L26) | `JobMatcher.keep()` | Rule-based filtering for target tech roles, India eligibility, & closed status. |
| Pre-AI Scoring | [app/ranking/scorer.py](file:///c:/PROJECTS/AI-Career-OS/app/ranking/scorer.py#L10) | `JobScorer.score()`, `classify_category()` | Scores pre-AI rank and assigns categories & location types. |
| Eligibility | [app/ranking/eligibility.py](file:///c:/PROJECTS/AI-Career-OS/app/ranking/eligibility.py#L4) | `is_explicitly_non_india()`, `is_job_closed()` | Enforces strict India targeting and detects closed/expired applications. |
| Persistence | [app/utils/db_handler.py](file:///c:/PROJECTS/AI-Career-OS/app/utils/db_handler.py#L88) | `save_jobs()` | Inserts or updates job records in SQLite database (`data/jobs.db`). |
| Discord Interface | [app/discord_bot/cogs/jobs.py](file:///c:/PROJECTS/AI-Career-OS/app/discord_bot/cogs/jobs.py#L103) | `jobs_today()`, `jobs_category()` | Queries SQLite DB directly and renders rich embeds for users. |
| AI Manager | [app/ai/providers/manager.py](file:///c:/PROJECTS/AI-Career-OS/app/ai/providers/manager.py#L14) | `ProviderManager.generate()` | Manages AI provider fallback chain, rate limits, and quota tracking. |
| AI Analyzer | [app/ai/analyzer.py](file:///c:/PROJECTS/AI-Career-OS/app/ai/analyzer.py#L21) | `JobAnalyzer.analyze_job()` | Evaluates jobs against Pydantic schema for Strong/Good/Possible/Reject tiers. |
| Asset Generator | [app/resume/generator.py](file:///c:/PROJECTS/AI-Career-OS/app/resume/generator.py#L17) | `AssetGenerator.generate_all()` | Generates tailored resume notes, cover letters, and outreach emails. |

---

## Key Design Principles
1. **Local-First & Privacy-Focused**: Data is persisted in a local SQLite WAL database. Profile data is kept local in markdown files.
2. **AI Independence & Cost Control**: Discovery and Discord UI function 100% without AI. AI API calls are capped at a daily budget of 25 jobs.
3. **Strict Truthfulness**: Asset generation is bound strictly to `config/resume.md` and `config/projects.md`. It never fabricates experience or metrics.

# AI Career OS — Repository Cleanup & Archaeology Report

## Overview
This document performs a complete audit of all files in the repository, classifying each as `PRODUCTION`, `TESTING`, `DOCUMENTATION`, `EXPERIMENTAL`, `GENERATED`, `POSSIBLY OBSOLETE`, or `DUPLICATE`.

> [!NOTE]
> Per audit safety guidelines, **no files have been deleted**. This document serves as an explicit guide for future cleanup operations.

---

## File Classification Table

| File Path | Classification | Purpose / Status | Delete Safety |
| :--- | :--- | :--- | :--- |
| `run_bot.py` | `PRODUCTION` | Main entry point for Discord bot & scheduled pipeline. | **Do Not Delete** |
| `app/main.py` | `PRODUCTION` | Core pipeline orchestration script. | **Do Not Delete** |
| `app/models.py` | `PRODUCTION` | `Job` dataclass model definition. | **Do Not Delete** |
| `app/config/manager.py` | `PRODUCTION` | YAML configuration loader. | **Do Not Delete** |
| `app/config/settings.py` | `PRODUCTION` | Settings dataclass loader. | **Do Not Delete** |
| `app/sources/manager.py` | `PRODUCTION` | Source plugin manager. | **Do Not Delete** |
| `app/sources/*.py` | `PRODUCTION` | Active ATS plugins (ashby, greenhouse, lever, yc, unstop, gfg, internshala, elitmus, remoteok, remotive). | **Do Not Delete** |
| `app/ranking/matcher.py` | `PRODUCTION` | Broad rule-based relevance filter. | **Do Not Delete** |
| `app/ranking/scorer.py` | `PRODUCTION` | Pre-AI rank calculator & category classifier. | **Do Not Delete** |
| `app/ranking/eligibility.py` | `PRODUCTION` | India eligibility & closed job detector. | **Do Not Delete** |
| `app/ranking/priority.py` | `PRODUCTION` | Post-AI priority score calculator. | **Do Not Delete** |
| `app/enrichment/job_parser.py` | `PRODUCTION` | Concurrent job description parser. | **Do Not Delete** |
| `app/enrichment/company.py` | `PRODUCTION` | Company intelligence enrichment module. | **Do Not Delete** |
| `app/enrichment/rules.py` | `PRODUCTION` | Heuristic fallback enrichment rules. | **Do Not Delete** |
| `app/utils/db_handler.py` | `PRODUCTION` | SQLite database connection & CRUD operations. | **Do Not Delete** |
| `app/utils/text.py` | `PRODUCTION` | URL cleaning & title normalization helpers. | **Do Not Delete** |
| `app/utils/logger.py` | `PRODUCTION` | Standard logging utility. | **Do Not Delete** |
| `app/utils/async_tools.py` | `PRODUCTION` | Parallel execution helper. | **Do Not Delete** |
| `app/utils/csv_handler.py` | `PRODUCTION` | CSV import/export utility. | **Do Not Delete** |
| `app/ai/analyzer.py` | `PRODUCTION` | AI job analysis module. | **Do Not Delete** |
| `app/ai/prompts.py` | `PRODUCTION` | System prompts & prompt injection safeguards. | **Do Not Delete** |
| `app/ai/schema.py` | `PRODUCTION` | Pydantic JSON schema definitions. | **Do Not Delete** |
| `app/ai/client.py` | `PRODUCTION` | AI client wrapper. | **Do Not Delete** |
| `app/ai/providers/*.py` | `PRODUCTION` | ProviderManager, Gemini, & Groq providers. | **Do Not Delete** |
| `app/resume/generator.py` | `PRODUCTION` | AssetGenerator for application assets. | **Do Not Delete** |
| `app/resume/manager.py` | `PRODUCTION` | ResumeManager loader for resume/projects. | **Do Not Delete** |
| `app/discord_bot/bot.py` | `PRODUCTION` | Discord Bot setup & Cog loader. | **Do Not Delete** |
| `app/discord_bot/cogs/*.py` | `PRODUCTION` | Discord Slash Command Cogs (jobs, pipeline, followup). | **Do Not Delete** |
| `app/notifier.py` | `PRODUCTION` | Discord webhook notification handler. | **Do Not Delete** |
| `tests/*.py` | `TESTING` | Complete pytest test suite (168 unit tests). | Keep for CI/CD |
| `docs/*.md` | `DOCUMENTATION` | System architecture & defense documentation. | Keep |
| `scratch/*.py` | `EXPERIMENTAL` | Audit scripts and verification runs. | Safe to clean after audit |
| `*.log`, `*.txt` | `GENERATED` | Log files and text dumps (`pipeline_run.log`, `diagnostic.log`). | Safe to clean |
| `app/config.py` | `POSSIBLY OBSOLETE` | 205-byte stub file replaced by `app/config/manager.py`. | See analysis below |
| `app/scraper.py` | `POSSIBLY OBSOLETE` | 272-byte stub file replaced by `app/enrichment/job_parser.py`. | See analysis below |
| `app/connectors/*.py` | `POSSIBLY OBSOLETE` | 1-byte empty stubs (`api.py`, `html.py`, `json.py`, `rss.py`). | See analysis below |
| `app/sources/careers/*.py` | `POSSIBLY OBSOLETE` | 1-byte empty stubs (`anthropic.py`, `google.py`, `microsoft.py`, etc.). | See analysis below |

---

## Detailed Analysis of Possibly Obsolete Files

### 1. `app/config.py` (205 bytes)
- **Why it appears obsolete**: Contains a legacy stub function `load_config()`. The active production configuration manager used by all components is `app.config.manager.config`.
- **References**: Only imported by old experimental test scripts.
- **Confidence Level**: **High (99%)**. Deleting it will not affect production pipeline execution.

### 2. `app/scraper.py` (272 bytes)
- **Why it appears obsolete**: Contains a 4-line placeholder function. Active job description scraping is handled concurrently by `app.enrichment.job_parser.JobParser`.
- **References**: Not imported anywhere in active `app/` codebase.
- **Confidence Level**: **High (99%)**. Safe to remove.

### 3. `app/connectors/` (`api.py`, `html.py`, `json.py`, `rss.py`) (1 byte each)
- **Why it appears obsolete**: Empty 1-byte placeholder files created during initial setup for hypothetical connectors.
- **References**: Not imported anywhere in `app/`.
- **Confidence Level**: **High (100%)**. Safe to remove.

### 4. `app/sources/careers/` (`anthropic.py`, `google.py`, `microsoft.py`, etc.) (1 byte each)
- **Why it appears obsolete**: Empty 1-byte placeholder stubs for individual company career scrapers. Active career scraping is performed via Ashby, Greenhouse, and Lever API slugs configured in `config/sources.yaml` and `config/startups.yaml`.
- **References**: Not imported in `SourceManager`.
- **Confidence Level**: **High (100%)**. Safe to remove.

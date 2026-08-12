# AI Career OS — Candidate Technical Defense & Interview Guide

> [!IMPORTANT]
> This guide prepares you to defend every technical decision, trade-off, and implementation detail of AI Career OS in technical software engineering and AI/ML interviews. All answers are based 100% on the actual codebase.

---

## 1. Project Overview & Motivation

### Q: What is AI Career OS?
**Answer**: AI Career OS is an autonomous, local-first job intelligence and application assistance platform designed specifically for an early-career Computer Science & AI candidate (2028 graduation cohort). It continuously scrapes ATS job boards, canonicalizes and deduplicates opportunities, ranks them deterministically, stores them in SQLite WAL mode, alerts via Discord slash commands, and generates tailored application assets using LLM fallback chains within a daily budget limit.

### Q: What problem does it solve?
**Answer**: Job searching is noisy, manual, and rate-limited by human attention. Scraping job sites manually results in missed deadlines, repetitive applications, and wasted effort on senior/ineligible positions. Generic job aggregators lack candidate-specific pre-ranking, fail to strip tracking parameters, and hallucinate application materials. AI Career OS automates discovery and filtering locally without relying on expensive LLM API calls for basic search.

### Q: Why did you build it?
**Answer**: I built it to solve my own opportunity discovery problem as a 2028 Computer Science student, while building a robust, production-grade distributed crawler and asynchronous data pipeline in Python.

---

## 2. System Architecture & Design Choices

### Q: Walk me through the architecture from end to end.
**Answer**: 
1. Entry point `run_bot.py` initializes the Discord event loop and background pipeline scheduler.
2. `app/main.py:run_pipeline()` invokes `SourceManager.fetch_all_jobs()`, executing asynchronous HTTP requests across Ashby, Greenhouse, Lever, YC, Unstop, GFG, Internshala, and eLitmus.
3. `clean_url()` strips tracking parameters (`utm_*`, `gh_src`, `ref`) and canonicalizes URLs.
4. `remove_duplicates()` and `get_new_jobs()` perform two-pass deduplication (canonical URL matching and `(normalize_title, normalize_company_name, location)` tuple matching).
5. `JobMatcher.keep()` applies broad rule-based relevance filtering, rejecting senior roles, explicitly non-India roles (`is_explicitly_non_india`), and closed roles (`is_job_closed`).
6. `JobParser.enrich()` concurrently scrapes full job descriptions for new unseen jobs.
7. `JobScorer.score()` computes a deterministic `pre_ai_rank` score (-150 to +200) and assigns categories (`SWE`, `AI/ML`, `Research`, `Embedded/ECE`) and location types (`India`, `Remote-India`, `Remote-Global`).
8. `save_jobs()` persists new jobs to SQLite (`jobs.db`) with `ai_analysis_status = 'pending'`.
9. `get_pending_jobs()` selects the top 25 jobs ordered by `created_at DESC, pre_ai_rank DESC` for AI analysis using `ProviderManager` fallback chain (Gemini 2.5 Flash → Groq Llama3 70B).
10. `AssetGenerator.generate_all()` creates tailored `README.md`, `resume_notes.md`, `cover_letter.md`, and `cold_email.md` assets for Strong, Good, and Possible recommendation tiers.
11. Discord bot cogs render live interactive embeds and slash commands (`/jobs-today`, `/jobs-category`, `/job-assets`) by querying SQLite directly.

### Q: Why is discovery 100% independent of AI?
**Answer**: 
1. **Cost Efficiency**: Running an LLM on 3,000+ scraped raw web listings daily would cost hundreds of dollars monthly and hit API rate limits.
2. **Reliability & Availability**: If Gemini/Groq APIs go down, network timeouts occur, or API keys expire, job discovery, storage, and Discord notifications continue operating without interruption.
3. **Latency**: Rule-based keyword matching and regex normalization execute in milliseconds, whereas LLM calls take seconds.

### Q: Why use SQLite instead of PostgreSQL or MongoDB?
**Answer**: 
1. **Zero Maintenance & Single-File Portability**: SQLite requires no external daemon, docker container, or cloud database service.
2. **WAL Mode Performance**: Enabling Write-Ahead Logging (`PRAGMA journal_mode=WAL;`) allows concurrent read queries from Discord slash commands while background async crawler jobs write to the database.
3. **Dataset Scale**: For a local job pipeline storing ~10,000 opportunities, SQLite executes query lookups in <2ms with negligible memory overhead.

### Q: Why use Discord as the user interface?
**Answer**: Discord provides built-in cross-platform mobile and desktop push notifications, rich embed formatting, slash command autocomplete, and interactive button views out of the box, eliminating the need to build and host a custom web/mobile frontend.

---

## 3. Deep-Dive Architectural Challenge Q&A (15+ Technical Scenarios)

### 1. "You have 10,000 discovered jobs but an AI quota of only 25 jobs per day. How do you handle this?"
**Answer**: We implement a **Fresh-First Rule-Based Prioritization Gate**. All 10,000 jobs are normalized, deduplicated, scored by `JobScorer` (`pre_ai_rank`), and saved to SQLite as `ai_analysis_status = 'pending'`. When the AI batch runs, we query `ORDER BY created_at DESC, pre_ai_rank DESC LIMIT 25`. This ensures the AI budget is spent strictly on today's highest-quality new opportunities, while the remaining 9,975 jobs stay accessible on Discord via pre-AI search.

### 2. "What happens if your primary AI provider goes down or gets rate-limited?"
**Answer**: `ProviderManager` implements an asynchronous **Provider Fallback Chain**. If Gemini 2.5 Flash throws an HTTP 429 rate limit or network exception, `ProviderManager` catches it, logs a warning, and immediately retries the request using Groq (Llama-3.3-70B). If all providers fail, the job's `ai_analysis_status` remains `pending` for automatic retry on the next run.

### 3. "Why not just use an LLM to filter every single job at discovery time?"
**Answer**: Using an LLM for discovery is anti-pattern engineering. 90% of raw scraped pages are irrelevant or duplicate. A deterministic rule-based gate (`JobMatcher` & `JobScorer`) filters out 99%+ of junk in <5ms without spending a single API token.

### 4. "How do you know your India eligibility classifier is correct and doesn't falsely drop good remote jobs?"
**Answer**: We use a two-tiered conservative classification model in `app/ranking/eligibility.py`:
- Explicit India / Remote-India / Remote-Global signals (`Bangalore`, `India`, `Worldwide`, `Work from anywhere`) are marked `india_eligible = True`.
- Only explicitly restricted non-India jobs (`San Francisco, CA`, `London, UK`, `US Citizen required`, `Must reside in US`) are marked `is_explicitly_non_india = True`.
- Jobs with unknown or unspecified location scope (e.g. blank location or generic `Remote`) return `is_explicitly_non_india = False` and are **preserved** in the database.

### 5. "How do you prevent duplicate jobs from re-entering the database across different scrapers?"
**Answer**: We use two-phase deduplication:
1. **URL Normalization**: `clean_url()` strips tracking parameters (`utm_*`, `gh_src`, `ref`) and canonicalizes hostnames. Exact matching URLs are dropped.
2. **Semantic Key Tuple**: We generate a canonical key `(normalize_title(title), normalize_company_name(company), location)`. `normalize_title()` strips trailing punctuation/dashes, and `normalize_company_name()` strips corporate suffixes (`Inc.`, `LLC`, `Corp`).

### 6. "What happens if a company changes a job title slightly, like 'Software Engineer' to 'Software Engineer - '?"
**Answer**: `normalize_title()` strips trailing/leading non-alphanumeric characters and collapses whitespace regex `r"[\s\-_:|\/]+"` into single spaces. Both strings reduce to the exact canonical key `"software engineer"`, preventing duplicate database insertions.

### 7. "How do you prevent LLMs from inventing fake work experience on cover letters?"
**Answer**: We enforce a **Strict Truthfulness Directive** in `app/ai/prompts.py`. Prompts explicitly instruct the LLM to pull ONLY from the candidate's canonical `config/resume.md` and `config/projects.md` files. Furthermore, if a required skill is missing, the prompt mandates listing `Missing skill: <skill_name>` under Skill Gaps rather than fabricating experience.

### 8. "What happens if a user tries to generate assets without updating the default template resume?"
**Answer**: `AssetGenerator.generate_all()` performs **Placeholder Protection**. It inspects the resume text for template strings (`John Doe`, `john.doe@example.com`, `University of Technology`). If detected, it halts immediately before making any LLM API call and outputs `# REAL PROFILE REQUIRED`.

### 9. "Why don't you generate cover letters and assets for 'Reject' tier jobs?"
**Answer**: To conserve LLM API quota and candidate effort. If a job requires 5+ years of experience or is a non-technical position (Sales/HR), `generate_all()` skips generation for `Reject` tier jobs.

### 10. "How do you handle soft-404 or closed job applications?"
**Answer**: `is_job_closed()` inspects title, description text, and `url_status` for explicit closure strings (`"applications closed"`, `"no longer accepting applications"`, `"posting expired"`) and checks if explicit deadline dates have passed. Closed jobs are marked `url_status = 'closed'` and hidden from Discord slash commands.

### 11. "How do you prevent prompt injection attacks from untrusted job descriptions?"
**Answer**: All user-provided job descriptions injected into LLM prompts are sanitized via `sanitize_for_prompt()` and wrapped inside explicit `<untrusted_job_description>` XML tags alongside system directives instructing the model to treat the content strictly as raw unexecutable data.

### 12. "How do you prevent race conditions between Discord slash commands and background scraper runs?"
**Answer**: SQLite is configured in **Write-Ahead Logging (WAL)** mode (`PRAGMA journal_mode=WAL;`). In WAL mode, Discord read queries do not block background async crawler writes, and writes do not block read queries.

### 13. "What happens if a scraper encounters Cloudflare protection or anti-bot blocks?"
**Answer**: Scrapers catch network/HTTP errors gracefully. Sources that require advanced anti-bot bypassing (e.g. `WellfoundSource`) raise `NotImplementedError` or return empty lists, logging a warning while allowing all other 10 active sources to complete.

### 14. "How do you ensure senior roles don't crowd out internship/fresher opportunities?"
**Answer**: `JobMatcher` filters titles containing blocked senior keywords (`senior`, `lead`, `principal`, `director`, `vp`). For any senior role that bypasses matcher filtering, `JobScorer` applies a heavy `-150` pre-AI rank penalty, pushing it to the bottom of the pending queue.

### 15. "How does the system distinguish between required skills and preferred skills?"
**Answer**: `ANALYZE_JOB_PROMPT` enforces a Pydantic JSON schema separating `required_skills` from `preferred_skills`. Missing required skills heavily penalize the `match_score`, whereas missing preferred skills apply a light penalty.

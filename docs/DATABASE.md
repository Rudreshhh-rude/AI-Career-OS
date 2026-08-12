# AI Career OS — Database Architecture & Schema

## Overview
AI Career OS uses an embedded, local-first **SQLite 3** database located at `data/jobs.db`.

Database access is configured with **Write-Ahead Logging (WAL)** mode ([app/utils/db_handler.py](file:///c:/PROJECTS/AI-Career-OS/app/utils/db_handler.py#L16)):
```python
_conn.execute("PRAGMA journal_mode=WAL;")
_conn.execute("PRAGMA synchronous=NORMAL;")
```
WAL mode allows concurrent read operations (e.g. Discord bot slash commands) while background discovery pipeline writes take place without database locking errors.

---

## 1. Data Model (`Job` Dataclass)
The database mapping corresponds to the `Job` dataclass ([app/models.py](file:///c:/PROJECTS/AI-Career-OS/app/models.py#L5)):

| Column Name | SQLite Data Type | Purpose & Description |
| :--- | :--- | :--- |
| `id` | `INTEGER PRIMARY KEY` | Auto-incrementing primary key identifier. |
| `title` | `TEXT` | Original job position title. |
| `company` | `TEXT` | Hiring organization name. |
| `location` | `TEXT` | Raw location string from job board (e.g. `"Bangalore, India"`). |
| `url` | `TEXT UNIQUE` | Canonical application URL (cleaned of tracking params). |
| `source` | `TEXT` | Discovery source plugin identifier (e.g. `"Ashby (OpenAI)"`). |
| `description` | `TEXT` | Full scraped job description. |
| `experience` | `TEXT` | Required experience text snippet. |
| `employment_type` | `TEXT` | Full-time, Part-time, Internship, Contract. |
| `salary` | `TEXT` | Disclosed compensation details. |
| `skills` | `JSON / TEXT` | JSON string array of detected tech skills. |
| `fresher_friendly` | `BOOLEAN` | Pre-AI / AI flag for early-career suitability. |
| `eligible_2028` | `BOOLEAN` | Flag indicating eligibility for 2028 graduation cohort. |
| `is_startup` | `BOOLEAN` | Flag indicating startup company classification. |
| `recommendation_tier` | `TEXT` | `Strong`, `Good`, `Possible`, `Reject`, or `Unknown`. |
| `india_eligible` | `BOOLEAN` | Flag for India / Remote-India / Remote-Global eligibility. |
| `location_type` | `TEXT` | `India`, `Remote-India`, `Remote-Global`, `US`, `Europe`, `Other`, `Unknown`. |
| `work_mode` | `TEXT` | `On-site`, `Hybrid`, `Remote`, `Unknown`. |
| `job_category` | `TEXT` | `SWE`, `AI/ML`, `Research`, `Embedded/ECE`, `Internship`, `New Grad`, `Startup`. |
| `url_status` | `TEXT` | `unchecked`, `valid`, `closed`, `expired`, `404`, `dead`. |
| `should_apply` | `BOOLEAN` | Boolean candidate recommendation decision. |
| `match_score` | `INTEGER` | 0-100 overall match percentage score. |
| `required_skills` | `JSON / TEXT` | Mandatory skills extracted by AI analysis. |
| `preferred_skills` | `JSON / TEXT` | Nice-to-have skills extracted by AI analysis. |
| `missing_skills` | `JSON / TEXT` | Candidate missing skills identified by AI analysis. |
| `skill_gaps` | `JSON / TEXT` | Structured array of missing skill gap objects. |
| `intelligence` | `JSON / TEXT` | Deep role intelligence (interview topics, difficulty). |
| `ai_reason` | `TEXT` | Summary rationale provided by AI provider. |
| `assets` | `JSON / TEXT` | Generated application assets dictionary metadata. |
| `priority_score` | `INTEGER` | Post-AI priority score (0-100). |
| `pre_ai_rank` | `INTEGER` | Rule-based pre-AI rank score (-150 to +200). |
| `ai_analysis_status` | `TEXT` | `pending`, `success`, `failed`, `deferred`. |
| `ai_provider` | `TEXT` | Model provider used for analysis (e.g. `gemini`, `groq`). |
| `status` | `TEXT` | Application tracking state: `New`, `Saved`, `Applied`, `Interview`, `Offer`, `Rejected`, `Archive`, `hidden`, `expired`. |
| `created_at` | `TIMESTAMP` | System ingestion timestamp (`CURRENT_TIMESTAMP`). |

---

## 2. Pending vs. Analyzed Jobs
- **Pending Jobs** (`ai_analysis_status = 'pending'`): Opportunities discovered, normalized, deduplicated, and ranked by `JobScorer`. Fully queryable on Discord.
- **Analyzed Jobs** (`ai_analysis_status = 'success'`): Opportunities evaluated by `JobAnalyzer` with populated `recommendation_tier`, `match_score`, `skill_gaps`, and `intelligence`.

---

## 3. How Deduplication Interacts with SQLite
Before inserting new scraped jobs:
1. `get_existing_urls()` queries `SELECT url FROM jobs WHERE url IS NOT NULL`.
2. `get_existing_keys()` queries `SELECT title, company, location FROM jobs` and computes canonical tuple keys `(normalize_title(t), normalize_company_name(c), loc)`.
3. `get_new_jobs()` excludes matches before fetching full descriptions or inserting records, keeping SQLite database clean.

---

## 4. How Discord Queries SQLite
Discord commands query SQLite directly via standard SQL queries:
- **`/jobs-today`**: Queries `WHERE created_at >= datetime('now', '-24 hours') AND status NOT IN ('hidden', 'closed', 'expired') ORDER BY priority_score DESC, created_at DESC`.
- **`/jobs-category`**: Queries `WHERE job_category LIKE '%<category>%' AND status NOT IN ('hidden', 'closed', 'expired') ORDER BY priority_score DESC, created_at DESC`.

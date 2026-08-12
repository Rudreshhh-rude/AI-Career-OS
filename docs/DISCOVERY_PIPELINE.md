# AI Career OS — Discovery Pipeline Deep Dive

## Overview
The Discovery Pipeline is responsible for identifying, fetching, normalizing, deduplicating, filtering, and scoring job opportunities across multiple public job boards and ATS platforms.

Crucially, **Discovery does NOT depend on AI APIs**. If Gemini, Groq, or internet connection to LLM providers fail entirely, the discovery pipeline continues to fetch, filter, rank, store, and display new opportunities on Discord seamlessly.

---

## 1. Source Fetching & Plugin Architecture
Job fetching is managed by `SourceManager` ([app/sources/manager.py](file:///c:/PROJECTS/AI-Career-OS/app/sources/manager.py#L18)). Active source plugins dynamically register from [app/sources/](file:///c:/PROJECTS/AI-Career-OS/app/sources/):

| Source Plugin | Target Board / API | Configuration Source |
| :--- | :--- | :--- |
| `AshbySource` | Ashby Posting API (`/posting-api/job-board/{slug}`) | [config/sources.yaml](file:///c:/PROJECTS/AI-Career-OS/config/sources.yaml) + [config/startups.yaml](file:///c:/PROJECTS/AI-Career-OS/config/startups.yaml) |
| `GreenhouseSource` | Greenhouse Boards API (`/v1/boards/{slug}/jobs`) | `sources.yaml` + `startups.yaml` |
| `LeverSource` | Lever Postings API (`/v0/postings/{slug}?mode=json`) | `sources.yaml` + `startups.yaml` |
| `YCSource` | YC WorkAtAStartup & HackerNews Jobs | `sources.yaml` (`yc.top_count`) |
| `UnstopSource` | Unstop Early Career Jobs API | Automated API endpoint |
| `GFGSource` | GeeksforGeeks Jobs Portal | Automated API endpoint |
| `InternshalaSource` | Internshala Internship Search | Automated scraper |
| `eLitmusSource` | eLitmus Fresher Jobs Portal | Automated API endpoint |
| `RemoteOKSource` | RemoteOK API | Public API endpoint |
| `RemotiveSource` | Remotive Developer Jobs API | Public API endpoint |

Jobs are returned as standardized `Job` dataclass instances ([app/models.py](file:///c:/PROJECTS/AI-Career-OS/app/models.py#L5)).

---

## 2. URL Normalization
All discovered URLs pass through `clean_url()` ([app/utils/text.py](file:///c:/PROJECTS/AI-Career-OS/app/utils/text.py#L35)):
1. Strips tracking & affiliate parameters (`utm_source`, `utm_medium`, `utm_campaign`, `utm_content`, `utm_term`, `gh_src`, `gh_jid`, `ref`, `refid`, `source`, `_kx`, `trk`, `s`).
2. Lowercases URL scheme and netloc hostname.
3. Strips trailing slashes from path (`/jobs/123/` → `/jobs/123`).

---

## 3. Deduplication
Deduplication occurs in two phases using `remove_duplicates()` and `get_new_jobs()` ([app/utils/db_handler.py](file:///c:/PROJECTS/AI-Career-OS/app/utils/db_handler.py#L156)):

### Phase 1: Canonical URL Matching
If two scraped listings resolve to the exact same normalized URL, the duplicate is dropped immediately.

### Phase 2: Normalized Key Matching
A canonical tuple key is computed for each job:
```python
key = (
    normalize_title(job.title),
    normalize_company_name(job.company),
    (job.location or "").strip().lower()
)
```
- `normalize_title()` ([app/utils/text.py](file:///c:/PROJECTS/AI-Career-OS/app/utils/text.py#L25)): Lowercases, removes trailing punctuation (`-`, `:`, `|`, `/`), and collapses multiple spaces. (`"Software Engineer - "` → `"software engineer"`).
- `normalize_company_name()` ([app/utils/text.py](file:///c:/PROJECTS/AI-Career-OS/app/utils/text.py#L5)): Strips legal suffixes (`Inc.`, `LLC`, `Corp`, `Ltd.`) and non-alphanumeric characters. (`"Databricks, Inc."` → `"databricks"`).

If a job key or canonical URL already exists in SQLite, it is excluded from enrichment and persistence.

---

## 4. Relevance & Eligibility Gate (`JobMatcher.keep`)
`JobMatcher.keep()` ([app/ranking/matcher.py](file:///c:/PROJECTS/AI-Career-OS/app/ranking/matcher.py#L26)) acts as a strict broad relevance filter:

1. **Closed Job Detection (`is_job_closed`)**: Rejects jobs containing explicit closure signals (`"applications closed"`, `"no longer accepting applications"`, `"posting expired"`, `url_status='closed'`).
2. **Strict India Eligibility (`is_explicitly_non_india`)**: Rejects jobs explicitly restricted to non-India locations (US-only, Europe-only, UK-only, Canada-only) or requiring non-India work authorization (`US Citizen`, `Green Card`, `Authorized to work in US`). Jobs with unknown or generic `Remote` locations are **preserved**.
3. **Blacklist Check**: Rejects blacklisted company slugs configured in [config/profile.yaml](file:///c:/PROJECTS/AI-Career-OS/config/profile.yaml).
4. **Senior Title Rejection**: Rejects experienced roles containing blocked keywords (`senior`, `sr`, `lead`, `staff`, `principal`, `director`, `vp`, `head`, `manager`).
5. **Technical Signal Requirement**: Requires at least one target role or technical keyword in title or description (`engineer`, `developer`, `ai`, `ml`, `research`, `embedded`, `hardware`, `intern`).
6. **Rule Score Threshold**: Evaluates cumulative score against `rule_matcher_min_score` (default: 2).

---

## 5. Pre-AI Ranking & Classification (`JobScorer.score`)
`JobScorer` ([app/ranking/scorer.py](file:///c:/PROJECTS/AI-Career-OS/app/ranking/scorer.py#L10)) scores and classifies jobs deterministically before any AI call:

### Pre-AI Rank Calculation
Scores start at baseline 0 and apply adjustments:
- **Fresher / Intern Signal**: +80 points for explicit intern/fresher keywords in title.
- **Target Tech Keyword**: +50 points for AI/ML/SWE/Research keywords.
- **Company Reputation**: +40 points for top-tier companies configured in settings.
- **Startup Boost**: +20 points for verified startup board postings.
- **Senior Penalty**: -150 points for senior title keywords (pushes senior roles to the bottom of the pending backlog).
- **3+ Years Experience Penalty**: -150 points for descriptions requiring 3+ years experience.

### Category Classification (`classify_category`)
Assigns category flags:
- `AI/ML`: AI/ML titles excluding non-technical roles (Sales, Marketing, Account Executive).
- `SWE`: Software engineering titles excluding Developer Relations / Marketing.
- `Research`: Research Scientist / Lab roles.
- `Embedded/ECE`: Genuine hardware/firmware/FPGA/electronics signals.
- `Internship`: Title/description intern keywords.
- `New Grad`: Early-career/fresher titles excluding senior management or non-target graduation cohort years.

### Location Classification (`classify_location`)
Assigns `location_type` (`India`, `Remote-India`, `Remote-Global`, `US`, `Europe`, `Other`, `Unknown`), `work_mode` (`On-site`, `Hybrid`, `Remote`, `Unknown`), and `india_eligible` boolean.

---

## 6. SQLite Persistence & Timing
New enriched jobs are saved via `save_jobs()` ([app/utils/db_handler.py](file:///c:/PROJECTS/AI-Career-OS/app/utils/db_handler.py#L88)). They are assigned:
```sql
ai_analysis_status = 'pending'
created_at = CURRENT_TIMESTAMP
```
At this exact moment, jobs are fully visible to Discord commands (`/jobs-today`, `/jobs-category`) regardless of whether AI providers are reachable.

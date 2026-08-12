# AI Career OS — AI Pipeline & Analysis Architecture

## Overview
The AI Pipeline performs deep secondary analysis and asset generation for top-ranked job opportunities. Unlike traditional LLM wrappers that evaluate every scraped link, AI Career OS enforces a strict **budget-capped, fresh-first selection model**.

---

## 1. ProviderManager & Fallback Chain
AI providers are orchestrated by `ProviderManager` ([app/ai/providers/manager.py](file:///c:/PROJECTS/AI-Career-OS/app/ai/providers/manager.py#L14)). It maintains an ordered provider fallback chain configured in [config/settings.yaml](file:///c:/PROJECTS/AI-Career-OS/config/settings.yaml):

```text
Primary Provider: GeminiProvider (gemini-2.5-flash)
      │ (on rate-limit HTTP 429, quota exhaustion, or network timeout)
      ▼
Fallback Provider 1: GroqProvider (llama-3.3-70b-versatile)
      │ (on secondary provider failure)
      ▼
Fallback Provider 2: Additional configured API providers
```

### Key ProviderManager Features
- **Quota & Cost Tracking**: Tracks daily token usage and call counts per provider (`daily_quota: 25`).
- **Graceful Failover**: Automatically switches to the next provider upon failure without crashing the pipeline.
- **Provider Exhaustion**: If all providers exhaust their quotas, `ProviderManager` flags exhaustion and defers remaining jobs safely.

---

## 2. Fresh-First AI Selection Model
AI analysis is invoked in [app/main.py](file:///c:/PROJECTS/AI-Career-OS/app/main.py#L140). The candidate selection query enforces fresh-first ordering:

```python
pending_jobs = get_pending_jobs()
# Sort fresh-first by created_at DESC, then pre_ai_rank DESC
pending_jobs = sorted(
    pending_jobs, 
    key=lambda j: (j.created_at or '', j.pre_ai_rank or 0), 
    reverse=True
)
target_batch = pending_jobs[:max_jobs_per_run] # max 25 jobs per run
```

### Why Fresh-First?
1. **Recency Advantage**: Newly posted jobs have higher application response rates.
2. **Quota Efficiency**: If 1,000 pending jobs exist in the database, the system prioritizes today's 25 highest-ranked jobs rather than wasting budget on older backlog.
3. **Backlog Preservation**: Unanalyzed jobs remain safely in SQLite with `ai_analysis_status = 'pending'` for future pipeline runs.

---

## 3. Strict Grading Rubric & Tier Assignment
`JobAnalyzer.analyze_job()` ([app/ai/analyzer.py](file:///c:/PROJECTS/AI-Career-OS/app/ai/analyzer.py#L21)) prompts the AI provider using `ANALYZE_JOB_PROMPT` ([app/ai/prompts.py](file:///c:/PROJECTS/AI-Career-OS/app/ai/prompts.py#L1)) and parses the structured response against `JobAnalysisResult` schema ([app/ai/schema.py](file:///c:/PROJECTS/AI-Career-OS/app/ai/schema.py#L26)):

```json
{
  "recommendation_tier": "Strong",
  "match_score": 88,
  "eligible_2028": true,
  "india_eligible": true,
  "location_type": "India",
  "work_mode": "Hybrid",
  "job_category": "SWE",
  "required_skills": ["Python", "PyTorch", "C++"],
  "missing_skills": ["Kubernetes"],
  "skill_gaps": [
    {
      "skill": "Kubernetes",
      "importance": "Preferred",
      "reason": "Container orchestration preferred for backend deployment."
    }
  ],
  "intelligence": {
    "role_level": "Intern",
    "interview_topics": ["PyTorch Models", "Python Profiling"],
    "difficulty": "Medium"
  }
}
```

### Tier Grading Rubric
- **Strong**: High candidate skill match, 2028 eligible, realistic junior/intern experience requirements.
- **Good**: Suitable early-career role, 2028 eligible, minor acceptable skill gaps.
- **Possible**: Meaningful relevance, but contains minor uncertainty regarding skills or experience.
- **Reject**: Requires 3+ years senior experience, explicitly rejects students, or is a non-technical role (Sales, Marketing, HR).

---

## 4. Quota Exhaustion & Error Recovery

### What happens when AI providers are unavailable?
1. **Pipeline Continuity**: `JobAnalyzer` catches API exceptions or quota exhaustion errors.
2. **Status Preservation**: Failed or un-analyzed jobs retain `ai_analysis_status = 'pending'`.
3. **Zero Data Loss**: Jobs remain stored in SQLite with full `pre_ai_rank`, `job_category`, and `india_eligible` metadata intact.
4. **Discord Availability**: Discord users can still query and view all discovered pending jobs via `/jobs-today` and `/jobs-category`.
5. **Automatic Retry**: `retry_failed_jobs()` ([app/utils/db_handler.py](file:///c:/PROJECTS/AI-Career-OS/app/utils/db_handler.py#L464)) resets failed jobs back to `pending` for subsequent pipeline execution.

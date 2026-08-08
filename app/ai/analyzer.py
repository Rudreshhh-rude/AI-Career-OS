import json
from app.ai.schema import JobAnalysis

from app.ai.providers import get_provider_manager
from app.ai.prompts import ANALYZE_JOB_PROMPT


class JobAnalyzer:

    def __init__(self):
        self.manager = get_provider_manager()
        self._diagnostics_printed = False


    async def analyze(self, job):
        if job.ai_analysis_status == "success":
            # Prevent duplicate analysis
            return job

        if not job.description or "failed to fetch" in job.description.lower() or job.description == "INVALID_DESCRIPTION" or len(job.description.strip()) < 50:
            job.recommendation_tier = "Unknown"
            job.should_apply = False
            job.match_score = 0
            job.ai_reason = "Insufficient data or failed to fetch description."
            job.ai_analysis_status = "description_failed"
            job.ai_provider = "none"
            return job

        from app.utils.text import sanitize_for_prompt
        prompt = ANALYZE_JOB_PROMPT.format(
            job=sanitize_for_prompt(job.description)
        )

        try:
            if not self._diagnostics_printed:
                print("="*40)
                print("DIAGNOSTIC LOG FOR JOB:", job.title, "at", job.company)
                print("DESCRIPTION LENGTH:", len(job.description.strip()))
                print("AI PROVIDER CALLING...")
                
            data, provider_name = await self.manager.generate_structured(prompt, JobAnalysis)
            
            if not self._diagnostics_printed:
                print("AI PROVIDER RESPONSE RECEIVED")
                print("AI PROVIDER NAME:", provider_name)
                print("MATCH SCORE:", data.match_score)
                print("AI ANALYSIS STATUS: success")
                print("="*40)
                self._diagnostics_printed = True

            job.recommendation_tier = data.recommendation_tier
            job.india_eligible = data.india_eligible
            job.location_type = data.location_type
            job.work_mode = data.work_mode
            job.is_startup = data.is_startup
            job.job_category = data.job_category
            job.should_apply = data.recommendation_tier in ["Strong", "Good", "Possible"]
            
            job.match_score = data.match_score
            job.eligible_2028 = data.eligible_2028
            job.fresher_friendly = data.fresher_friendly
            job.experience = data.experience_required
            job.salary = data.salary
            job.required_skills = data.required_skills
            job.preferred_skills = data.preferred_skills
            job.missing_skills = data.missing_skills
            job.intelligence = data.intelligence.model_dump() if data.intelligence else {}
            job.ai_reason = data.reason
            job.ai_analysis_status = "success"
            job.ai_provider = provider_name

        except Exception as e:
            error_str = str(e).lower()
            if "429" in error_str or "quota" in error_str or "resource_exhausted" in error_str or "rate limit" in error_str:
                job.ai_analysis_status = "rate_limited"
            else:
                job.ai_analysis_status = "failed"
            print(f"AI Provider error: {e}")

        return job
from app.ai.providers.manager import ProviderManager
from app.resume.manager import ResumeManager
from app.config.manager import config
from app.ai.prompts import (
    RESUME_OPTIMIZATION_PROMPT,
    COVER_LETTER_PROMPT,
    COLD_EMAIL_PROMPT
)
from app.utils.logger import logger

class AssetGenerator:
    def __init__(self):
        self.provider_manager = ProviderManager()
        self.resume_mgr = ResumeManager()
        self.resources = config.load("resources.yaml")

    async def generate_all(self, job):
        assets = {}
        resume_context = self.resume_mgr.get_full_context()
        
        placeholders = ["John Doe", "john.doe@example.com", "Your Name", "example.com", "University of Technology"]
        if any(p in resume_context for p in placeholders):
            logger.warning("Placeholder profile detected in resume/projects. Skipping fake asset generation.")
            assets["README"] = "# REAL PROFILE REQUIRED\nYour resume or projects files contain placeholder data. Please update `config/resume.md` and `config/projects.md` with your real information before assets can be generated."
            assets["placeholder_error"] = True
            return assets
            
        tier = getattr(job, "recommendation_tier", "Unknown")
        
        if tier in ["Strong", "Good", "Possible"]:
            from app.utils.text import sanitize_for_prompt
            safe_desc = sanitize_for_prompt(job.description)
            
            try:
                prompt = RESUME_OPTIMIZATION_PROMPT.format(
                    resume=resume_context,
                    job=safe_desc
                )
                res, _ = await self.provider_manager.generate(prompt)
                assets["resume_notes"] = res
                
                cl_prompt = COVER_LETTER_PROMPT.format(
                    resume=resume_context,
                    job=safe_desc
                )
                res, _ = await self.provider_manager.generate(cl_prompt)
                assets["cover_letter"] = res
                
                email_prompt = COLD_EMAIL_PROMPT.format(
                    resume=resume_context,
                    job=safe_desc
                )
                res, _ = await self.provider_manager.generate(email_prompt)
                assets["cold_email"] = res
                
            except Exception as e:
                logger.error(f"Failed to generate application assets: {e}")
                
            assets["README"] = self._generate_readme(job)
            
        return assets
        
    def _generate_readme(self, job):
        company_data = getattr(job, "company_intelligence", {})
        job_intel = getattr(job, "intelligence", {})
        
        gaps_md = ""
        skill_gaps = getattr(job, "skill_gaps", [])
        for gap in skill_gaps:
            skill = gap.get("skill", "") if isinstance(gap, dict) else gap.skill
            importance = gap.get("importance", "") if isinstance(gap, dict) else gap.importance
            reason = gap.get("reason", "") if isinstance(gap, dict) else gap.reason
            
            gaps_md += f"### {skill} ({importance})\n"
            gaps_md += f"**Reason**: {reason}\n"
            
            res = self.resources.get(skill, self.resources.get(skill.lower().capitalize(), []))
            if res:
                gaps_md += "**Resources**:\n"
                for r in res:
                    gaps_md += f"- {r}\n"
            gaps_md += "\n"
            
        interview_md = ""
        topics = job_intel.get("interview_topics", []) if isinstance(job_intel, dict) else getattr(job_intel, "interview_topics", [])
        questions = job_intel.get("likely_questions", []) if isinstance(job_intel, dict) else getattr(job_intel, "likely_questions", [])
        
        if topics:
            interview_md += "**Topics**: " + ", ".join(topics) + "\n\n"
        if questions:
            interview_md += "**Likely Questions**:\n"
            for q in questions:
                interview_md += f"- {q}\n"
                
        diff = job_intel.get('difficulty', 'Unknown') if isinstance(job_intel, dict) else getattr(job_intel, 'difficulty', 'Unknown')
        comp = job_intel.get('competition_level', 'Unknown') if isinstance(job_intel, dict) else getattr(job_intel, 'competition_level', 'Unknown')
        effort = job_intel.get('application_effort', 'Unknown') if isinstance(job_intel, dict) else getattr(job_intel, 'application_effort', 'Unknown')
        deadline = job_intel.get('application_deadline', 'Unknown') if isinstance(job_intel, dict) else getattr(job_intel, 'application_deadline', 'Unknown')
        urgency = job_intel.get('urgency', 'Unknown') if isinstance(job_intel, dict) else getattr(job_intel, 'urgency', 'Unknown')
        
        readme = f"""# {job.title} @ {job.company}

## 📊 Application Priority: {getattr(job, 'priority_score', 0)}/100
- **Resume Match**: {job.match_score}%
- **Application Effort**: {effort}
- **Deadline**: {deadline} (Urgency: {urgency})
- **Role Difficulty**: {diff}
- **Competition**: {comp}
- **Salary**: {job.salary if job.salary else 'Unknown'}

---

## 🏢 Company Intelligence
- **Industry**: {company_data.get('industry', 'Unknown')}
- **Size**: {company_data.get('size', 'Unknown')}
- **Remote Policy**: {company_data.get('remote_policy', 'Unknown')}
- **Summary**:
{company_data.get('summary', 'No summary available.')}

---

## 🎯 Skill Gaps & Learning
{gaps_md if gaps_md else "No critical skill gaps identified."}

---

## 🎙️ Interview Preparation
{interview_md if interview_md else "No specific interview prep generated."}

---

## 📝 Generated Assets
- `cover_letter.md`: Tailored cover letter
- `cold_email.md`: Short, punchy email for the hiring manager
- `resume_notes.md`: Suggestions to tweak your resume before applying
"""
        return readme

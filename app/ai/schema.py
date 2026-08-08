from pydantic import BaseModel, Field, model_validator
from typing import Optional


class CompanyProfile(BaseModel):
    industry: str
    products: str
    size: str
    remote_policy: str
    tech_stack: list[str]
    summary: str


class SkillGap(BaseModel):
    skill: str
    importance: str = Field(description="'Critical', 'Recommended', or 'Nice to Have'")
    reason: str


class JobIntelligence(BaseModel):
    role_level: str = Field(description="'Intern', 'Junior', 'Mid', or 'Senior'")
    interview_topics: list[str]
    difficulty: str = Field(description="'Easy', 'Medium', or 'Hard'")
    estimated_interview_match: int
    likely_questions: list[str]
    learning_value: int = Field(description="Score from 0-100 on how much the candidate will learn")
    competition_level: str = Field(description="'Low', 'Medium', 'High', or 'Very High'")
    application_effort: str = Field(description="'Easy', 'Standard', or 'High'")
    application_deadline: str = Field(description="Estimated deadline date or 'Unknown'")
    urgency: str = Field(description="'Low', 'Medium', 'High', or 'Critical'")


class JobAnalysis(BaseModel):
    recommendation_tier: str = Field(description="'Strong', 'Good', 'Possible', or 'Reject'")
    match_score: int
    eligible_2028: bool
    india_eligible: bool
    location_type: str = Field(description="'India', 'Remote-India', 'Remote-Global', 'US-only', 'Other-country', or 'Unknown'")
    work_mode: str = Field(description="'Remote', 'Hybrid', or 'Onsite'")
    is_startup: bool
    job_category: str = Field(description="'internship', 'new_grad', 'research', 'ai_ml', 'software', 'hardware', 'startup', or 'other'")
    fresher_friendly: bool
    experience_required: str
    salary: str
    required_skills: list[str]
    preferred_skills: list[str]
    missing_skills: list[str]
    skill_gaps: list[SkillGap] = Field(default_factory=list)
    intelligence: Optional[JobIntelligence] = Field(default=None, description="Required ONLY if recommendation_tier is Strong, Good, or Possible. Omit if Reject.")
    reason: str

    @model_validator(mode='after')
    def validate_intelligence(self):
        if self.recommendation_tier in ["Strong", "Good", "Possible"] and not self.intelligence:
            raise ValueError("intelligence is REQUIRED for Strong, Good, and Possible recommendation tiers.")
        return self
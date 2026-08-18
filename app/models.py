from dataclasses import dataclass, field


@dataclass
class Job:

    title: str
    company: str
    location: str
    url: str
    source: str

    description: str = ""

    experience: str = ""
    employment_type: str = ""
    salary: str = ""

    skills: list[str] = field(default_factory=list)

    fresher_friendly: bool = False
    eligible_2028: bool = False
    is_startup: bool = False

    # AI Analysis
    recommendation_tier: str = "Unknown"
    india_eligible: bool = False
    location_type: str = "Unknown"
    work_mode: str = "Unknown"
    job_category: str = "Unknown"
    url_status: str = "unchecked"
    should_apply: bool = False
    match_score: int = 0
    required_skills: list[str] = field(default_factory=list)
    preferred_skills: list[str] = field(default_factory=list)
    missing_skills: list[str] = field(default_factory=list)
    skill_gaps: list = field(default_factory=list)
    intelligence: dict = field(default_factory=dict)
    ai_reason: str = ""
    assets: dict = field(default_factory=dict)
    priority_score: int = 0
    pre_ai_rank: int = 0
    ai_analysis_status: str = "pending"
    ai_provider: str = ""
    created_at: str = ""
    
    company_signal: str = "Unknown"
    ppo_signal: str = "Unknown"
    ppo_evidence: str = ""
    noc_confidence: str = "Unknown"
    internship_duration: str = "Unknown"
    timeline_fit: str = "Unknown"
    stipend_tier: str = "Unknown"
    career_priority: int = 0

    def is_relevant(self):

        keywords = [
            "ai",
            "machine learning",
            "software",
            "python",
            "data",
            "developer",
            "engineer",
            "intern",
            "backend",
            "llm",
            "genai",
        ]

        title = self.title.lower()

        return any(
            keyword in title
            for keyword in keywords
        )
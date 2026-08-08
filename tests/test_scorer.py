import pytest
from app.models import Job
from app.ranking.scorer import JobScorer
from unittest.mock import patch

@pytest.fixture
def mock_config():
    def fake_load(filename):
        if filename == "profile.yaml":
            return {
                "education": {"graduation_year": 2028},
                "preferences": {"locations": ["remote", "india"]}
            }
        return {}
    with patch("app.ranking.scorer.config.load", side_effect=fake_load):
        yield

def test_job_scorer(mock_config):
    scorer = JobScorer()
    
    job = Job(
        title="Intern",
        company="OpenAI",
        location="Remote",
        url="http",
        description="2028 grads. AI.",
        source="Test"
    )
    
    scored_job = scorer.score(job)
    
    # OpenAI is an AI company (should trigger AI keyword points)
    # Intern + 2028 -> should get fresher points
    assert scored_job.quality_score > 0

def test_pre_ai_rank_internship_vs_senior():
    scorer = JobScorer()
    
    intern_job = Job(
        title="AI Engineer Intern",
        company="StartupX",
        location="Remote",
        url="http://intern",
        source="YC",
        description="Looking for an intern for 2028 graduation."
    )
    
    senior_job = Job(
        title="Senior AI Engineer",
        company="StartupX",
        location="Remote",
        url="http://senior",
        source="YC",
        description="Requires deep expertise."
    )
    
    scorer.score(intern_job)
    scorer.score(senior_job)
    
    assert intern_job.pre_ai_rank > senior_job.pre_ai_rank
    assert senior_job.pre_ai_rank < 0
    assert intern_job.pre_ai_rank > 0

def test_manager_in_description_not_rejected():
    scorer = JobScorer()
    job = Job(
        title="Software Engineer",
        company="StartupX",
        location="Remote",
        url="http://normal",
        source="YC",
        description="You will report directly to the Engineering Manager and work with senior engineers. Looking for a new grad."
    )
    scorer.score(job)
    assert job.pre_ai_rank > 0  # Should not get -100 penalty

def test_early_career_boost():
    scorer = JobScorer()
    job = Job(
        title="Software Engineer, Early Career",
        company="Notion",
        location="Remote",
        url="http://early",
        source="Ashby",
        description="We are hiring early career software engineers."
    )
    scorer.score(job)
    # early career (med_pos +20) + dev signals = 20+ (plus company tier if in list)
    assert job.pre_ai_rank >= 18

def test_experience_penalty():
    scorer = JobScorer()
    job = Job(
        title="Software Engineer",
        company="BigTech",
        location="Remote",
        url="http://exp",
        source="Greenhouse",
        description="Must have 5+ years of experience required in Python."
    )
    scorer.score(job)
    # -30 for 5+ years, +10 for Python = -20
    assert job.pre_ai_rank < 0  

def test_pre_ai_rank_internship_vs_senior_original(mock_config):
    scorer = JobScorer()
    
    # Needs a mock for keywords since we use them
    # We can inject fake keywords by patching config.load in the test or just letting the real one load.
    # The real keywords.yaml is loaded at the module level in scorer.py.

    # 1. Internship at Unknown Company
    job_intern = Job(
        title="AI Engineer Intern",
        company="UnknownStartup",
        location="Remote",
        url="http1",
        description="We are looking for a new grad or intern for 2028 batch.",
        source="Test"
    )
    
    # 2. Senior-like job at Tier 1 Company (Anthropic is Tier 1 in profile.yaml)
    job_senior = Job(
        title="Software Engineer",
        company="Anthropic",
        location="Remote",
        url="http2",
        description="We are looking for a software engineer with 5+ years of experience.",
        source="Test"
    )
    
    scored_intern = scorer.score(job_intern)
    scored_senior = scorer.score(job_senior)
    
    # Intern gets +50 for 'intern', 'new grad' etc.
    # Senior gets -100 for '5+ years' and +5 for Anthropic.
    assert scored_intern.pre_ai_rank > scored_senior.pre_ai_rank
    assert scored_intern.pre_ai_rank >= 50
    assert scored_senior.pre_ai_rank < 0

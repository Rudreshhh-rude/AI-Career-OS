import pytest
from unittest.mock import patch
from app.models import Job
from app.ranking.matcher import JobMatcher

@pytest.fixture
def mock_config():
    def fake_load(filename):
        if filename == "keywords.yaml":
            return {
                "positive": ["python", "ai", "machine learning"],
                "negative": ["senior", "manager", "lead", "staff"]
            }
        elif filename == "settings.yaml":
            return {
                "thresholds": {
                    "rule_matcher_min_score": 1
                }
            }
        return {}
        
    with patch("app.ranking.matcher.config.load", side_effect=fake_load):
        yield

def test_job_matcher_tech_role_required(mock_config):
    matcher = JobMatcher()
    
    # Non-technical role with entry-level keyword
    job = Job(
        title="Patient Care Specialist",
        company="HealthCorp",
        location="Remote",
        url="http://health",
        source="Remotive",
        description="Looking for an entry level candidate."
    )
    assert matcher.keep(job) is False
    
    # Technical role
    job_tech = Job(
        title="Software Engineer, Product",
        company="StartupX",
        location="Remote",
        url="http://tech",
        source="Ashby",
        description="Looking for an entry level candidate."
    )
    assert matcher.keep(job_tech) is True
    matcher = JobMatcher()
    
    # Matches positive, no negative
    job_good = Job(
        title="AI Intern",
        company="Test",
        location="Remote",
        url="http",
        description="We need python and machine learning.",
        source="Test"
    )
    assert matcher.keep(job_good) == True
    
    # Matches negative
    job_bad = Job(
        title="Senior AI Engineer",
        company="Test",
        location="Remote",
        url="http",
        description="We need python and machine learning.",
        source="Test"
    )
    assert matcher.keep(job_bad) == False
    
    # No matches
    job_neutral = Job(
        title="Data Analyst",
        company="Test",
        location="Remote",
        url="http",
        description="SQL and Tableau.",
        source="Test"
    )
    assert matcher.keep(job_neutral) == False

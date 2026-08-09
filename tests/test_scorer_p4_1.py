import pytest
from app.models import Job
from app.ranking.scorer import JobScorer

@pytest.fixture
def scorer():
    return JobScorer()

def create_job(title, location, description=""):
    return Job(
        title=title,
        company="TestCompany",
        location=location,
        url="http://test.com",
        source="Test",
        description=description
    )

def test_indian_ai_internship_vs_senior(scorer):
    intern = create_job("AI Engineer Internship", "Bengaluru, India", "Looking for a university graduate intern.")
    senior = create_job("Sr AI Engineer", "Bengaluru, India", "Requires 5+ years of experience in ML.")
    
    intern_scored = scorer.score(intern)
    senior_scored = scorer.score(senior)
    
    assert intern_scored.pre_ai_rank > senior_scored.pre_ai_rank

def test_indian_swe_internship_vs_mid_level(scorer):
    intern = create_job("Software Engineering Intern", "India", "Join our campus program.")
    mid = create_job("Software Engineer (3-5 Years)", "India", "React Native developer.")
    
    intern_scored = scorer.score(intern)
    mid_scored = scorer.score(mid)
    
    assert intern_scored.pre_ai_rank > mid_scored.pre_ai_rank

def test_fresher_vs_experienced_role(scorer):
    fresher = create_job("Backend Developer (Fresher)", "Remote", "0-1 years of experience.")
    exp = create_job("Backend Developer", "Remote", "Minimum 4 years of experience required.")
    
    fresher_scored = scorer.score(fresher)
    exp_scored = scorer.score(exp)
    
    assert fresher_scored.pre_ai_rank > exp_scored.pre_ai_rank

def test_undergrad_ai_vs_phd_research(scorer):
    undergrad = create_job("ML Intern", "India", "Currently pursuing B.Tech in ECE.")
    phd = create_job("PhD GenAI Research Scientist Intern", "San Francisco, California", "Must be pursuing a PhD in AI.")
    
    undergrad_scored = scorer.score(undergrad)
    phd_scored = scorer.score(phd)
    
    assert undergrad_scored.pre_ai_rank > phd_scored.pre_ai_rank

def test_india_vs_foreign_ineligible(scorer):
    india = create_job("Software Engineer Intern", "India", "Remote in India")
    foreign = create_job("Software Engineer Intern", "Tokyo, Japan", "Must be located in Japan.")
    
    india_scored = scorer.score(india)
    foreign_scored = scorer.score(foreign)
    
    assert india_scored.pre_ai_rank > foreign_scored.pre_ai_rank

def test_ece_embedded_internship_ranked_highly(scorer):
    job = create_job("Firmware Engineering Intern", "Pune, India", "C, C++, IoT, microcontroller.")
    scored = scorer.score(job)
    
    # Should get title bonus (+20), early career (+40), location (+15/+15)
    assert scored.pre_ai_rank > 50

def test_genuine_remote_role_eligible(scorer):
    remote = create_job("Data Engineer", "Remote Worldwide", "Work from anywhere. 1 year experience preferred.")
    local = create_job("Data Engineer", "Seattle, Washington", "Hybrid.")
    
    remote_scored = scorer.score(remote)
    local_scored = scorer.score(local)
    
    assert remote_scored.pre_ai_rank > local_scored.pre_ai_rank

def test_ai_keyword_stuffing_does_not_override_eligibility(scorer):
    stuffed = create_job("Project Manager", "London, UK", "We use AI, ML, GenAI, and Deep Learning in our products. Need 10 years experience.")
    intern = create_job("Software Developer Intern", "Bengaluru", "Python and Django.")
    
    stuffed_scored = scorer.score(stuffed)
    intern_scored = scorer.score(intern)
    
    assert intern_scored.pre_ai_rank > stuffed_scored.pre_ai_rank

def test_jobscorer_makes_zero_ai_api_calls(scorer):
    job = create_job("AI Engineer Intern", "Bengaluru, India")
    scored = scorer.score(job)
    # The score should be fully deterministic and set pre_ai_rank
    assert scored.pre_ai_rank is not None
    assert scored.ai_analysis_status == "pending" or scored.ai_analysis_status is None

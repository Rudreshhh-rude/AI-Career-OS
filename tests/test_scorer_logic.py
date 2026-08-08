import pytest
from app.models import Job
from app.ranking.scorer import JobScorer

@pytest.fixture
def scorer():
    return JobScorer()

def create_job(title, desc=""):
    return Job(
        title=title,
        company="Test Company",
        location="Remote, India",
        url="https://example.com",
        source="Unstop",
        description=desc
    )

def test_1_ai_internship_beats_unrelated_internship(scorer):
    # Test 1 — AI internship beats unrelated internship
    ai_intern = create_job("AI Engineer Internship", "Looking for a fresher to build ML models.")
    social_intern = create_job("Social Media Internship", "Help us grow our social media presence. Fresher welcome.")
    
    score_ai = scorer.score(ai_intern).pre_ai_rank
    score_social = scorer.score(social_intern).pre_ai_rank
    
    assert score_ai > score_social + 50, f"AI Intern ({score_ai}) should significantly outrank Social Intern ({score_social})"

def test_2_swe_beats_unrelated_business_role(scorer):
    # Test 2 — Software beats unrelated business role
    swe_intern = create_job("Backend Developer Intern", "Python, Django, APIs.")
    business_intern = create_job("Business Development Associate Intern", "Sales, client calling, leads.")
    
    score_swe = scorer.score(swe_intern).pre_ai_rank
    score_biz = scorer.score(business_intern).pre_ai_rank
    
    assert score_swe > score_biz + 50, f"SWE Intern ({score_swe}) should significantly outrank Business Intern ({score_biz})"

def test_3_fresher_priority(scorer):
    # Test 3 — Fresher priority
    fresher_ai = create_job("AI Engineer", "0-1 years of experience required.")
    senior_ai = create_job("AI Engineer", "3+ years of experience required.")
    
    score_fresher = scorer.score(fresher_ai).pre_ai_rank
    score_senior = scorer.score(senior_ai).pre_ai_rank
    
    assert score_fresher > score_senior + 50, f"Fresher AI ({score_fresher}) should outrank Senior AI ({score_senior})"

def test_4_ai_title_vs_incidental_ai_mention(scorer):
    # Test 4 — AI title vs incidental AI mention
    ai_role = create_job("AI Engineer Intern", "Build AI.")
    marketing_role = create_job("Marketing Intern", "Use AI tools like ChatGPT for marketing automation.")
    
    score_ai = scorer.score(ai_role).pre_ai_rank
    score_marketing = scorer.score(marketing_role).pre_ai_rank
    
    assert score_ai > score_marketing + 50, f"AI Role ({score_ai}) should outrank Marketing Role with AI mention ({score_marketing})"

def test_5_ece_relevance(scorer):
    # Test 5 — ECE relevance
    embedded_role = create_job("Embedded Systems Intern", "C, microcontrollers, IoT.")
    marketing_role = create_job("Marketing Intern", "Sales")
    
    score_ece = scorer.score(embedded_role).pre_ai_rank
    score_marketing = scorer.score(marketing_role).pre_ai_rank
    
    assert score_ece > score_marketing, f"ECE Role ({score_ece}) should outrank Marketing Role ({score_marketing})"

def test_6_indian_remote_relevance(scorer):
    # Test 6 — Indian/remote relevance
    india_role = create_job("Software Engineer Intern", "Remote, India")
    us_role = create_job("Software Engineer Intern", "San Francisco, USA")
    us_role.location = "San Francisco, USA" # Overwrite default
    us_role.description = "San Francisco, USA"
    
    score_india = scorer.score(india_role).pre_ai_rank
    score_us = scorer.score(us_role).pre_ai_rank
    
    assert score_india > score_us, f"India Role ({score_india}) should outrank US Role ({score_us})"

def test_7_seniority_penalty(scorer):
    # Test 7 — Seniority penalty
    senior_ai = create_job("Senior AI Engineer", "5 years experience required.")
    fresher_ai = create_job("AI Engineer Intern", "0-1 years experience.")
    
    score_senior = scorer.score(senior_ai).pre_ai_rank
    score_fresher = scorer.score(fresher_ai).pre_ai_rank
    
    assert score_fresher > score_senior + 50, f"Fresher AI ({score_fresher}) should outrank Senior AI ({score_senior})"

from unittest.mock import patch

def test_8_ai_isolation(scorer):
    # Test 8 — AI isolation
    with patch('app.ai.providers.manager.ProviderManager.generate_structured') as mock_gen_struct:
        with patch('app.ai.providers.manager.ProviderManager.generate') as mock_gen:
            ai_intern = create_job("AI Engineer Internship", "Looking for a fresher to build ML models.")
            scorer.score(ai_intern)
            
            mock_gen_struct.assert_not_called()
            mock_gen.assert_not_called()

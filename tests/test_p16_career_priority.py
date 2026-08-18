import pytest
from app.ranking.scorer import JobScorer
from app.models import Job

def test_classify_stipend():
    scorer = JobScorer()
    
    assert scorer.classify_stipend("35k INR", "") == "Both Semesters (₹30k+)"
    assert scorer.classify_stipend("", "stipend of ₹ 12,000 per month") == "One Semester (₹10k-29k)"
    assert scorer.classify_stipend("", "stipend: 5000 rs") == "Below Threshold (<₹10k)"
    assert scorer.classify_stipend("", "stipend is 50k inr") == "Both Semesters (₹30k+)"
    assert scorer.classify_stipend("", "unpaid") == "Unknown"
    
def test_classify_noc():
    scorer = JobScorer()
    assert scorer.classify_noc("Established", "") == "High"
    assert scorer.classify_noc("Recognized Startup", "") == "Medium"
    assert scorer.classify_noc("Unknown", "college NOC required") == "Medium"
    assert scorer.classify_noc("Early-Stage Startup", "") == "Low"

def test_classify_duration():
    scorer = JobScorer()
    assert scorer.classify_duration("duration is 6 months") == "Strong (3-6 months)"
    assert scorer.classify_duration("1 year internship") == "Long (6+ months)"
    assert scorer.classify_duration("2 months summer internship") == "Standard (2-3 months)"

def test_classify_timeline_fit():
    scorer = JobScorer()
    assert scorer.classify_timeline_fit("starting in 2026") == "High"
    assert scorer.classify_timeline_fit("graduates in 2027") == "Medium"
    assert scorer.classify_timeline_fit("urgent hiring") == "High"

def test_career_priority_sum():
    scorer = JobScorer()
    job = Job(title="Software Engineer Intern", company="OpenAI", location="Remote", url="", source="", description="remote 6 months internship, PPO offered. ₹50k stipend")
    # Set to startup to test company signal logic
    job.is_startup = False
    
    job = scorer.score(job)
    
    # Title SWE Intern -> +40
    # Description -> Remote (+10)
    # Early career bonus (Intern) -> +40
    # Stipend word -> +5
    # Expected pre_ai = 95
    assert job.pre_ai_rank >= 90
    
    assert job.company_signal == "Established"
    assert job.noc_confidence == "High"
    assert job.internship_duration == "Strong (3-6 months)"
    assert job.ppo_signal == "Explicit PPO"
    assert job.stipend_tier == "Both Semesters (₹30k+)"
    
    assert job.career_priority == job.pre_ai_rank + 115

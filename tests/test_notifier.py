import pytest
from app.models import Job
from app.notifier import get_digest_message

def test_notifier_passed_job():
    job1 = Job(
        title="Passed Job",
        company="Tier 1",
        location="Remote",
        url="http://apply.here",
        description="...",
        source="Test"
    )
    job1.recommendation_tier = "Strong"
    job1.match_score = 90
    job1.priority_score = 95
    job1.eligible_2028 = True
    job1.fresher_friendly = True
    job1.ai_reason = "Great match"
    
    msg = get_digest_message(
        scanned_count=100,
        relevant_count=10,
        ai_success_jobs=[job1],
        final_jobs=[job1],
        rate_limited_count=0,
        ai_failed_count=0
    )
    
    assert "Selected for AI: 1" in msg
    assert "Passed Job" in msg
    assert "Tier 1" in msg
    assert "http://apply.here" in msg

def test_notifier_zero_passed_jobs_shows_relevant():
    job1 = Job(
        title="Low Priority Job",
        company="Startup",
        location="Remote",
        url="http://low.priority",
        description="...",
        source="Test"
    )
    job1.should_apply = True
    job1.match_score = 50
    job1.priority_score = 40
    job1.ai_reason = "Not great"
    
    msg = get_digest_message(
        scanned_count=100,
        relevant_count=10,
        ai_success_jobs=[job1],
        final_jobs=[],
        rate_limited_count=0,
        ai_failed_count=0
    )
    
    assert "No Strong/Good/Possible jobs found today" in msg

def test_notifier_rate_limited_jobs():
    msg = get_digest_message(
        scanned_count=100,
        relevant_count=10,
        ai_success_jobs=[],
        final_jobs=[],
        rate_limited_count=4,
        ai_failed_count=0
    )
    
    assert "AI Analyzed: 0" in msg
    assert "4 jobs skipped due to AI rate limits (will retry)." in msg
    assert "Selected for AI: 4" in msg

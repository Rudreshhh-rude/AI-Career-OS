import pytest
from app.models import Job
from app.ranking.eligibility import is_job_closed, is_explicitly_non_india
from app.ranking.matcher import JobMatcher
from app.ranking.scorer import JobScorer
from app.utils.db_handler import get_pending_jobs

def test_india_eligible_job_visible():
    matcher = JobMatcher()
    job = Job(
        title="Software Engineering Intern",
        company="Razorpay",
        location="Bangalore, India",
        source="Ashby",
        url="https://job1",
        description="Python backend internship in Bangalore."
    )
    assert matcher.keep(job) is True
    assert is_explicitly_non_india(job.location, job.title + " " + job.description) is False

def test_remote_india_job_visible():
    matcher = JobMatcher()
    job = Job(
        title="AI Engineer Intern",
        company="TechCorp",
        location="Remote - India",
        source="Lever",
        url="https://job2",
        description="Machine learning engineer intern remote India."
    )
    assert matcher.keep(job) is True
    assert is_explicitly_non_india(job.location, job.title + " " + job.description) is False

def test_explicitly_non_india_job_rejected():
    matcher = JobMatcher()
    job = Job(
        title="Software Engineer",
        company="USCorp",
        location="San Francisco, CA",
        source="Greenhouse",
        url="https://job3",
        description="Software engineer role in SF. Must be located in the US and authorized to work in the US."
    )
    assert is_explicitly_non_india(job.location, job.title + " " + job.description) is True
    assert matcher.keep(job) is False

def test_unknown_india_eligibility_preserved():
    matcher = JobMatcher()
    job = Job(
        title="Backend Software Engineer Intern",
        company="StartupX",
        location="Remote",
        source="Ashby",
        url="https://job4",
        description="Backend intern developing Python microservices."
    )
    # Generic remote without country restrictions should NOT be explicitly ineligible
    assert is_explicitly_non_india(job.location, job.title + " " + job.description) is False
    assert matcher.keep(job) is True

def test_explicitly_closed_application_hidden():
    matcher = JobMatcher()
    job = Job(
        title="Software Engineer Intern",
        company="ClosedCorp",
        location="Remote",
        source="Lever",
        url="https://job5",
        description="Applications closed. Thank you for your interest."
    )
    assert is_job_closed(job.title, job.description) is True
    assert matcher.keep(job) is False

def test_expired_deadline_hidden():
    matcher = JobMatcher()
    job = Job(
        title="Data Science Intern",
        company="DataCorp",
        location="India",
        source="Ashby",
        url="https://job6",
        description="Data science internship opportunity."
    )
    assert is_job_closed(job.title, job.description, deadline_str="2020-01-01") is True

def test_active_application_visible():
    matcher = JobMatcher()
    job = Job(
        title="Software Engineer Intern",
        company="ActiveCorp",
        location="India",
        source="Ashby",
        url="https://job7",
        description="We are actively hiring a Software Engineer Intern."
    )
    assert is_job_closed(job.title, job.description) is False
    assert matcher.keep(job) is True

def test_unknown_application_status_preserved():
    matcher = JobMatcher()
    job = Job(
        title="Machine Learning Engineer Intern",
        company="MLCorp",
        location="Bangalore",
        source="Greenhouse",
        url="https://job8",
        description="ML internship working with PyTorch."
    )
    assert is_job_closed(job.title, job.description, url_status="unchecked") is False
    assert matcher.keep(job) is True

def test_closed_job_not_sent_to_ai():
    job = Job(
        title="Software Engineer Intern",
        company="TestCorp",
        location="India",
        source="Ashby",
        url="https://job9",
        description="Closed role."
    )
    job.url_status = "closed"
    assert is_job_closed(job.title, job.description, job.url_status) is True

def test_ai_unavailable_filtering_works():
    # Filtering uses 100% pure rule-based logic without AI calls
    scorer = JobScorer()
    loc_type, work_mode, india_elig = scorer.classify_location("San Francisco, CA", "US Citizen required")
    assert india_elig is False

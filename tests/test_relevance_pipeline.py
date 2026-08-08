import pytest
from app.models import Job
from app.ranking.matcher import JobMatcher
from app.ranking.scorer import JobScorer

# 15 Synthetic Jobs for testing lexical false positives and contextual negative keywords
synthetic_jobs = [
    # True Positives
    {"title": "AI Engineer Intern", "company": "TechCo", "desc": "Join our AI team as an intern. Must know Python and ML.", "expected_keep": True},
    {"title": "ML Intern", "company": "Startup", "desc": "Looking for 2028 grads for ML internship. Remote.", "expected_keep": True},
    {"title": "GenAI Intern", "company": "BigTech", "desc": "Generative AI internship for students in India.", "expected_keep": True},
    {"title": "Python Developer Intern", "company": "DevCo", "desc": "Write python backends as an intern.", "expected_keep": True},
    {"title": "AI/ML Graduate Engineer", "company": "Lab", "desc": "New grad AI/ML engineer. $ stipend provided.", "expected_keep": True},
    {"title": "Junior ML Engineer", "company": "AI Firm", "desc": "We are accepting 2028 graduates. Report to Engineering Manager.", "expected_keep": True},
    
    # True Negatives (Lexical and Rule-based)
    {"title": "Senior AI Engineer", "company": "BigTech", "desc": "5+ years of experience required.", "expected_keep": False},
    {"title": "Staff Software Engineer", "company": "TechCo", "desc": "Lead our AI efforts.", "expected_keep": False},
    {"title": "Engineering Manager", "company": "DevCo", "desc": "Manage a team of 10 developers.", "expected_keep": False},
    {"title": "Sales Executive", "company": "Retail", "desc": "Sell our products. Unrelated to tech.", "expected_keep": False},
    {"title": "Graphic Designer", "company": "Agency", "desc": "Design logos. Photoshop required.", "expected_keep": False},
    {"title": "Data Labeling Specialist", "company": "DataCo", "desc": "Label images. No coding required.", "expected_keep": False}, # Note: Might pass matcher due to "data", but should score low
    {"title": "ML Engineer", "company": "AI Startup", "desc": "Requires 5+ years experience.", "expected_keep": False}, # Not enough positive points, plus Gemini would kill it later.
    {"title": "Chair Designer", "company": "Furniture", "desc": "Design comfortable chairs for our office.", "expected_keep": False}, # Tests "ai" in "chair"
    {"title": "Email Marketer", "company": "Marketing", "desc": "Write emails for campaigns.", "expected_keep": False}, # Tests "ai" in "email"
    {"title": "HTML Developer", "company": "WebCo", "desc": "Write HTML and CSS.", "expected_keep": False}, # Tests "ml" in "html"
]

def test_relevance_pipeline():
    matcher = JobMatcher()
    scorer = JobScorer()
    
    for i, data in enumerate(synthetic_jobs):
        job = Job(
            title=data["title"],
            company=data["company"],
            location="Remote",
            url="http://example.com",
            description=data["desc"],
            source="Test"
        )
        
        keep = matcher.keep(job)
        if keep:
            scored_job = scorer.score(job)
            
        assert keep == data["expected_keep"], f"Failed on job {i+1}: {data['title']}"
        

import pytest
from unittest.mock import patch, MagicMock
from app.ai.analyzer import JobAnalyzer
from app.models import Job

@pytest.fixture
def mock_gemini():
    with patch("app.ai.analyzer.get_provider_manager") as MockProvider:
        manager = MockProvider.return_value
        
        # In the new architecture, manager.generate_structured returns a Tuple (Pydantic object, provider_name)
        from app.ai.schema import JobAnalysis
        from unittest.mock import AsyncMock
        manager.generate_structured = AsyncMock(return_value=(JobAnalysis.model_validate_json('''
        {
            "recommendation_tier": "Strong",
            "match_score": 85,
            "eligible_2028": true,
            "india_eligible": false,
            "location_type": "Remote-Global",
            "work_mode": "Remote",
            "is_startup": false,
            "job_category": "internship",
            "fresher_friendly": true,
            "experience_required": "0-1 years",
            "salary": "Unknown",
            "required_skills": ["Python"],
            "preferred_skills": ["AI"],
            "missing_skills": [],
            "reason": "Good match",
            "intelligence": {
                "role_level": "Junior",
                "interview_topics": ["Python"],
                "difficulty": "Easy",
                "estimated_interview_match": 80,
                "likely_questions": ["What is Python?"],
                "learning_value": 8,
                "competition_level": "High",
                "application_effort": "Low",
                "application_deadline": "Unknown",
                "urgency": "High"
            }
        }
        '''), "gemini"))
        yield manager

@pytest.mark.asyncio
async def test_analyzer(mock_gemini):
    analyzer = JobAnalyzer()
    
    job = Job(
        title="Intern",
        company="TestCo",
        location="Remote",
        url="http",
        description="We are looking for a Python intern to join our team and build cool things.",
        source="Test"
    )
    
    analyzed_job = await analyzer.analyze(job)
    
    assert analyzed_job.should_apply is True
    assert analyzed_job.recommendation_tier == "Strong"
    assert analyzed_job.match_score == 85
    assert analyzed_job.fresher_friendly is True
    assert analyzed_job.ai_analysis_status == "success"

@pytest.mark.asyncio
@patch("app.ai.analyzer.get_provider_manager")
async def test_analyzer_rate_limited(MockProvider):
    from unittest.mock import AsyncMock
    manager = MockProvider.return_value
    manager.generate_structured = AsyncMock(side_effect=Exception("429 RESOURCE_EXHAUSTED Quota Exceeded"))
    
    analyzer = JobAnalyzer()
    
    job = Job(
        title="Intern",
        company="TestCo",
        location="Remote",
        url="http",
        description="We are looking for a Python intern to join our team and build cool things.",
        source="Test"
    )
    
    analyzed_job = await analyzer.analyze(job)
    
    assert analyzed_job.ai_analysis_status == "rate_limited"
    assert analyzed_job.match_score == 0

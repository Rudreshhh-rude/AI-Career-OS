import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from app.resume.generator import AssetGenerator
from app.models import Job

@pytest.fixture
def mock_gemini():
    with patch("app.resume.generator.ProviderManager") as MockClient:
        instance = MockClient.return_value
        instance.generate = AsyncMock(side_effect=[
            ("Resume Notes", "groq"),
            ("Cover Letter", "groq"),
            ("Cold Email", "groq")
        ])
        yield instance

@pytest.fixture
def mock_resume_mgr():
    with patch("app.resume.generator.ResumeManager") as MockMgr:
        instance = MockMgr.return_value
        instance.get_full_context.return_value = "Test Resume"
        yield instance

def test_generator(mock_gemini, mock_resume_mgr):
    generator = AssetGenerator()
    
    job = Job(
        title="Intern",
        company="TestCo",
        location="Remote",
        url="http",
        description="We need python.",
        source="Test"
    )
    job.match_score = 95
    job.priority_score = 90
    job.recommendation_tier = "Strong"
    
    # Mock settings so threshold is 90
    with patch("app.resume.generator.config.load", return_value={"thresholds": {"resume_generation_min_score": 90}}):
        import asyncio
        assets = asyncio.run(generator.generate_all(job))
        
        assert "resume_notes" in assets
        assert "cover_letter" in assets
        assert "cold_email" in assets
        assert "README" in assets
        
        assert assets["resume_notes"] == "Resume Notes"
        assert assets["cover_letter"] == "Cover Letter"
        assert assets["cold_email"] == "Cold Email"
        assert "# Intern @ TestCo" in assets["README"]

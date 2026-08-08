import pytest
import aiohttp
from unittest.mock import AsyncMock, patch, MagicMock
from app.sources.remotive import RemotiveSource

@pytest.mark.asyncio
async def test_remotive_source():
    source = RemotiveSource()
    
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.raise_for_status = MagicMock()
    mock_response.json = AsyncMock(return_value={
        "jobs": [
            {
                "title": "Software Engineer",
                "company_name": "TestCo",
                "url": "https://remotive.com/job",
                "description": "Python developer",
                "candidate_required_location": "Worldwide"
            }
        ]
    })
    
    mock_session = MagicMock()
    mock_context = AsyncMock()
    mock_context.__aenter__.return_value = mock_response
    mock_session.get.return_value = mock_context
    
    jobs = await source.fetch_jobs(mock_session)
    
    assert len(jobs) == 1
    assert jobs[0].title == "Software Engineer"
    assert jobs[0].company == "TestCo"
    assert jobs[0].source == "Remotive"

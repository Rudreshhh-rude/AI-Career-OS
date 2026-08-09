import pytest
import aiohttp
from unittest.mock import AsyncMock, patch, MagicMock
from app.sources.elitmus import ELitmusSource
from app.models import Job

# Sample HTML mirroring real eLitmus structure
MOCK_HTML = """
<div class="px-2">
 <h6 class="fw-bold">
  <a class="alert-link text-dark" href="/jobs/123-software-intern">Software Intern</a>
 </h6>
 <div>Pratishthan Software</div>
 <span class="text-secondary">
  Full Time | Bangalore | Fresher (2026) | 6,25,000 | Stipend is 40,000 per month
 </span>
</div>
<div class="px-2">
 <h6 class="fw-bold">
  <a class="alert-link text-dark" href="/jobs/456-data-engineer">Data Engineer</a>
 </h6>
 <div>Missing Span Company</div>
</div>
<div class="px-2">
 <h6>No Link Title</h6>
 <div>Bad Company</div>
</div>
"""

@pytest.mark.asyncio
async def test_elitmus_successful_parsing():
    source = ELitmusSource()
    
    mock_session = AsyncMock()
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.text.return_value = MOCK_HTML
    
    mock_session.get = MagicMock()
    
    ctx1 = AsyncMock()
    ctx1.__aenter__.return_value = mock_response
    
    mock_response_fail = AsyncMock()
    mock_response_fail.status = 404
    
    ctx2 = AsyncMock()
    ctx2.__aenter__.return_value = mock_response_fail
    
    mock_session.get.side_effect = [ctx1, ctx2, ctx2, ctx2, ctx2]
    
    jobs = await source.fetch_jobs(mock_session)
    
    assert len(jobs) == 2
    
    # First job
    job1 = jobs[0]
    assert job1.title == "Software Intern"
    assert job1.company == "Pratishthan Software"
    assert job1.url == "https://www.elitmus.com/jobs/123-software-intern"
    assert job1.source == "eLitmus"
    assert job1.employment_type == "Full Time"
    assert job1.location == "Bangalore"
    assert job1.experience == "Fresher (2026)"
    assert "6,25,000" in job1.salary
    assert "Stipend is 40,000" in job1.salary
    assert job1.fresher_friendly is False # Existing logic must fill this
    assert job1.eligible_2028 is False
    
    # Second job (missing span)
    job2 = jobs[1]
    assert job2.title == "Data Engineer"
    assert job2.company == "Missing Span Company"
    assert job2.employment_type == "Full Time" # Default
    assert job2.location == "India" # Default

@pytest.mark.asyncio
async def test_elitmus_network_failure():
    source = ELitmusSource()
    mock_session = AsyncMock()
    mock_session.get.side_effect = aiohttp.ClientError("Connection refused")
    
    jobs = await source.fetch_jobs(mock_session)
    
    # Should handle gracefully and return empty
    assert jobs == []

@pytest.mark.asyncio
async def test_elitmus_zero_ai_calls():
    source = ELitmusSource()
    
    mock_session = AsyncMock()
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.text.return_value = MOCK_HTML
    mock_session.get = MagicMock()
    ctx1 = AsyncMock()
    ctx1.__aenter__.return_value = mock_response
    
    # We patch aiohttp to ensure NO other calls are made except to eLitmus
    with patch('aiohttp.ClientSession.post') as mock_post:
        # artificially force loop to break by raising exception on 2nd get
        mock_session.get.side_effect = [ctx1, Exception("Stop loop")]
        
        await source.fetch_jobs(mock_session)
        mock_post.assert_not_called()

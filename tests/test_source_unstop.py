import pytest
import aiohttp
from unittest.mock import AsyncMock, patch, MagicMock
from app.sources.unstop import UnstopSource
from app.sources.manager import SourceManager

@pytest.fixture
def source():
    return UnstopSource()

@pytest.mark.asyncio
async def test_unstop_internship_and_job_parsing(source):
    mock_session = AsyncMock()
    mock_session.get = MagicMock()
    
    # We will mock the get() context manager
    mock_ctx = AsyncMock()
    mock_resp = AsyncMock()
    mock_resp.status = 200
    
    mock_resp.json.return_value = {
        "data": {
            "data": [
                {
                    "title": "Data Science Intern",
                    "organisation": {"name": "TestCorp"},
                    "seo_url": "data-science-intern-testcorp-123",
                    "details": "<p>Full description here</p>",
                    "locations": [{"name": "Bangalore"}],
                    "jobDetail": {"type": "wfh"},
                    "approved_date": "2026-08-08 00:00:00 GMT+0530"
                }
            ]
        }
    }
    
    mock_ctx.__aenter__.return_value = mock_resp
    mock_session.get.return_value = mock_ctx
    
    # We only want to return this data on the first page, and empty on the second page
    # to stop pagination early and speed up the test.
    def mock_get(url, *args, **kwargs):
        ctx = MagicMock()
        resp = AsyncMock()
        resp.status = 200
        if "&page=1&" in url:
            resp.json.return_value = {
                "data": {
                    "data": [
                        {
                            "title": "Software Engineer",
                            "organisation": {"name": "TestCorp"},
                            "seo_url": "software-engineer-testcorp-123",
                            "details": "<p>Description</p>",
                            "locations": [{"name": "Mumbai"}],
                            "jobDetail": {"type": "office"},
                            "approved_date": "2026-08-08 00:00:00 GMT+0530"
                        }
                    ]
                }
            }
        else:
            resp.json.return_value = {"data": {"data": []}}
        ctx.__aenter__.return_value = resp
        return ctx

    mock_session.get.side_effect = mock_get
    
    jobs = await source.fetch_jobs(mock_session)
    
    assert len(jobs) == 2 # 1 for internship (page 1), 1 for job (page 1)
    
    # Check that both categories were requested
    call_urls = [call.args[0] for call in mock_session.get.call_args_list]
    assert any("opportunity=internships" in url for url in call_urls)
    assert any("opportunity=jobs" in url for url in call_urls)
    
    # Check title, company, url, description, remote, location
    job = jobs[0]
    assert job.title == "Software Engineer"
    assert job.company == "TestCorp"
    # url should be https://unstop.com/internships/... or /jobs/...
    assert "https://unstop.com" in job.url
    assert "software-engineer-testcorp-123" in job.url
    assert job.description == "<p>Description</p>"
    assert job.location == "Mumbai"

@pytest.mark.asyncio
async def test_unstop_missing_fields(source):
    mock_session = AsyncMock()
    mock_session.get = MagicMock()
    
    def mock_get(url, *args, **kwargs):
        ctx = MagicMock()
        resp = AsyncMock()
        resp.status = 200
        if "&page=1&" in url and "internships" in url:
            resp.json.return_value = {
                "data": {
                    "data": [
                        {
                            "title": "Missing Company Intern",
                            "organisation": None,
                            "seo_url": None,
                            "details": None,
                            "locations": [],
                            "jobDetail": None
                        }
                    ]
                }
            }
        else:
            resp.json.return_value = {"data": {"data": []}}
        ctx.__aenter__.return_value = resp
        return ctx

    mock_session.get.side_effect = mock_get
    
    jobs = await source.fetch_jobs(mock_session)
    assert len(jobs) == 1
    
    job = jobs[0]
    assert job.company == "Unstop"
    assert job.location == "India"
    assert job.description == ""
    assert job.url == "https://unstop.com/internships"

@pytest.mark.asyncio
async def test_unstop_wfh_remote(source):
    mock_session = AsyncMock()
    mock_session.get = MagicMock()
    
    def mock_get(url, *args, **kwargs):
        ctx = MagicMock()
        resp = AsyncMock()
        resp.status = 200
        if "&page=1&" in url and "internships" in url:
            resp.json.return_value = {
                "data": {
                    "data": [
                        {
                            "title": "WFH Intern",
                            "jobDetail": {"type": "wfh"},
                            "locations": [{"name": "Bangalore"}]
                        }
                    ]
                }
            }
        else:
            resp.json.return_value = {"data": {"data": []}}
        ctx.__aenter__.return_value = resp
        return ctx

    mock_session.get.side_effect = mock_get
    
    jobs = await source.fetch_jobs(mock_session)
    assert len(jobs) == 1
    assert jobs[0].location == "Remote, Bangalore"

@pytest.mark.asyncio
async def test_unstop_malformed_listing_skip(source):
    mock_session = AsyncMock()
    mock_session.get = MagicMock()
    
    def mock_get(url, *args, **kwargs):
        ctx = MagicMock()
        resp = AsyncMock()
        resp.status = 200
        if "&page=1&" in url and "internships" in url:
            resp.json.return_value = {
                "data": {
                    "data": [
                        {"missing_title_entirely": "yes"}, # Malformed
                        {"title": "Valid Intern"} # Valid
                    ]
                }
            }
        else:
            resp.json.return_value = {"data": {"data": []}}
        ctx.__aenter__.return_value = resp
        return ctx

    mock_session.get.side_effect = mock_get
    
    jobs = await source.fetch_jobs(mock_session)
    assert len(jobs) == 1
    assert jobs[0].title == "Valid Intern"

@pytest.mark.asyncio
async def test_unstop_http_failure_handling(source):
    mock_session = AsyncMock()
    mock_session.get = MagicMock()
    
    def mock_get(url, *args, **kwargs):
        ctx = MagicMock()
        resp = AsyncMock()
        if "&page=1&" in url:
            resp.status = 500 # Failure on page 1
        else:
            resp.status = 200
            resp.json.return_value = {"data": {"data": []}}
        ctx.__aenter__.return_value = resp
        return ctx

    mock_session.get.side_effect = mock_get
    
    # Should not crash
    jobs = await source.fetch_jobs(mock_session)
    assert len(jobs) == 0

@pytest.mark.asyncio
async def test_unstop_empty_page_stops_pagination(source):
    mock_session = AsyncMock()
    mock_session.get = MagicMock()
    
    def mock_get(url, *args, **kwargs):
        ctx = MagicMock()
        resp = AsyncMock()
        resp.status = 200
        resp.json.return_value = {"data": {"data": []}} # Always empty
        ctx.__aenter__.return_value = resp
        return ctx

    mock_session.get.side_effect = mock_get
    
    await source.fetch_jobs(mock_session)
    
    # Should only be called for page 1 of internships and page 1 of jobs
    call_urls = [call.args[0] for call in mock_session.get.call_args_list]
    assert len(call_urls) == 2

def test_unstop_source_registration():
    manager = SourceManager()
    assert any(isinstance(s, UnstopSource) for s in manager.sources)

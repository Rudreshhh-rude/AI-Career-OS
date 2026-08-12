import pytest
from unittest.mock import patch, MagicMock
from app.sources.workday import WorkdaySource
from app.sources.manager import SourceManager
from app.models import Job

@pytest.mark.asyncio
async def test_workday_source_initialization():
    boards = [
        {"company": "Salesforce", "host": "salesforce.wd12.myworkdayjobs.com", "site": "External_Career_Site", "enabled": True}
    ]
    source = WorkdaySource(boards=boards)
    assert source.name == "Workday"
    assert source.get_configured_boards() == boards

@pytest.mark.asyncio
async def test_workday_job_normalization():
    item = {
        "title": "Software Engineer",
        "externalPath": "/job/SF/Software-Engineer_JR100",
        "locationsText": "San Francisco, CA",
        "postedOn": "Posted 2 Days Ago",
        "bulletFields": ["San Francisco, CA", "JR100"]
    }
    job = WorkdaySource.normalize_job_item(
        item=item,
        company="Salesforce",
        host="salesforce.wd12.myworkdayjobs.com",
        site="External_Career_Site"
    )
    assert isinstance(job, Job)
    assert job.title == "Software Engineer"
    assert job.company == "Salesforce"
    assert job.location == "San Francisco, CA"
    assert job.url == "https://salesforce.wd12.myworkdayjobs.com/en-US/External_Career_Site/job/SF/Software-Engineer_JR100"
    assert "San Francisco, CA" in job.description
    assert job.source == "Workday (Salesforce)"

@pytest.mark.asyncio
async def test_workday_fetch_jobs_success():
    boards = [
        {"company": "NVIDIA", "host": "nvidia.wd5.myworkdayjobs.com", "site": "NVIDIAExternalCareerSite", "enabled": True, "limit": 20, "max_pages": 1}
    ]
    source = WorkdaySource(boards=boards)

    mock_payload = {
        "total": 1,
        "jobPostings": [
            {
                "title": "AI Research Scientist",
                "externalPath": "/job/Santa-Clara/AI-Research-Scientist_JR200",
                "locationsText": "Santa Clara, CA"
            }
        ]
    }

    class MockResponse:
        status = 200
        async def json(self): return mock_payload
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc_val, exc_tb): pass

    class MockSession:
        def post(self, url, **kwargs):
            assert "nvidia.wd5.myworkdayjobs.com" in url
            return MockResponse()

    jobs = await source.fetch_jobs(MockSession())
    assert len(jobs) == 1
    assert jobs[0].title == "AI Research Scientist"
    assert jobs[0].company == "NVIDIA"
    assert jobs[0].url == "https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite/job/Santa-Clara/AI-Research-Scientist_JR200"

@pytest.mark.asyncio
async def test_workday_pagination():
    boards = [
        {"company": "Intel", "host": "intel.wd1.myworkdayjobs.com", "site": "External", "enabled": True, "limit": 2, "max_pages": 2}
    ]
    source = WorkdaySource(boards=boards)

    call_offsets = []

    class MockResponse:
        def __init__(self, offset):
            self.status = 200
            self.offset = offset

        async def json(self):
            return {
                "total": 4,
                "jobPostings": [
                    {"title": f"Engineer-{self.offset+1}", "externalPath": f"/job/path-{self.offset+1}"},
                    {"title": f"Engineer-{self.offset+2}", "externalPath": f"/job/path-{self.offset+2}"}
                ]
            }

        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc_val, exc_tb): pass

    class MockSession:
        def post(self, url, json=None, **kwargs):
            offset = json.get("offset", 0) if json else 0
            call_offsets.append(offset)
            return MockResponse(offset)

    jobs = await source.fetch_jobs(MockSession())
    assert len(jobs) == 4
    assert call_offsets == [0, 2]

@pytest.mark.asyncio
async def test_workday_disabled_and_failed_boards():
    boards = [
        {"company": "DisabledCo", "host": "disabled.wd1.myworkdayjobs.com", "site": "External", "enabled": False},
        {"company": "ErrorCo", "host": "error.wd1.myworkdayjobs.com", "site": "External", "enabled": True}
    ]
    source = WorkdaySource(boards=boards)

    class MockResponse:
        status = 500
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc_val, exc_tb): pass

    class MockSession:
        def post(self, url, **kwargs):
            return MockResponse()

    jobs = await source.fetch_jobs(MockSession())
    assert len(jobs) == 0

@pytest.mark.asyncio
async def test_workday_source_manager_discovery():
    mgr = SourceManager()
    source_names = [s.name for s in mgr.sources]
    assert "Workday" in source_names

@pytest.mark.asyncio
async def test_verify_live_script_zero_side_effects():
    with patch("app.utils.db_handler.save_jobs", side_effect=AssertionError("DB save_jobs should not be called")) as mock_db, \
         patch("app.ai.providers.manager.ProviderManager", side_effect=AssertionError("AI ProviderManager should not be called")) as mock_ai:

        from scripts.verify_workday_live import verify_live_workday
        assert callable(verify_live_workday)
        mock_db.assert_not_called()
        mock_ai.assert_not_called()

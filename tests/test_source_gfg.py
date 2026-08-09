import pytest
from app.sources.gfg import GFGSource
from app.models import Job

@pytest.fixture
def mock_gfg_response():
    return {
        "results": [
            {
                "job_id": "test_1",
                "designation": {"text": "Data Scientist"},
                "organization": {"name": "Test Company"},
                "location": ["Bengaluru", "Mumbai"],
                "apply_link": "https://example.com/apply",
                "description": "<p>We are hiring!</p>",
                "salary": "As per industry standards",
                "experience": "Fresher"
            },
            {
                "job_id": "test_2",
                "title": "Software Engineer",
                "organization": "Another Corp",
                "location": "Remote",
                "slug": "software-eng",
                "apply_link": "",
                "description": {"text": "Great job"}
            }
        ]
    }

class AsyncMockSession:
    def __init__(self, responses, should_fail=False):
        self.responses = responses
        self.should_fail = should_fail
        self.call_count = 0

    def get(self, url, headers=None):
        self.call_count += 1
        return AsyncMockContextManager(
            self.responses.get(self.call_count, {}), 
            self.should_fail
        )

class AsyncMockContextManager:
    def __init__(self, json_data, should_fail):
        self.json_data = json_data
        self.should_fail = should_fail

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass

    def raise_for_status(self):
        if self.should_fail:
            raise Exception("Mock HTTP Error")

    async def json(self):
        return self.json_data


@pytest.mark.asyncio
async def test_gfg_source_parsing(mock_gfg_response):
    source = GFGSource()
    
    # Mocking session to return jobs on page 1, empty on page 2
    session = AsyncMockSession({
        1: mock_gfg_response,
        2: {"results": []}
    })
    
    jobs = await source.fetch_jobs(session)
    
    assert len(jobs) == 2
    
    # Test Job 1 (dict formats)
    assert jobs[0].title == "Data Scientist"
    assert jobs[0].company == "Test Company"
    assert jobs[0].location == "Bengaluru, Mumbai"
    assert jobs[0].url == "https://example.com/apply"
    assert jobs[0].source == "GeeksforGeeks"
    
    # Test Job 2 (string formats and fallback URL)
    assert jobs[1].title == "Software Engineer"
    assert jobs[1].company == "Another Corp"
    assert jobs[1].location == "Remote"
    assert jobs[1].url == "https://practice.geeksforgeeks.org/jobs/software-eng"
    assert jobs[1].description == "Great job"


@pytest.mark.asyncio
async def test_gfg_source_failure():
    source = GFGSource()
    session = AsyncMockSession({}, should_fail=True)
    
    jobs = await source.fetch_jobs(session)
    # Should gracefully return empty list on failure
    assert jobs == []

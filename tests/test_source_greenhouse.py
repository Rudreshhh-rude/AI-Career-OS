import pytest
from app.sources.greenhouse import GreenhouseSource

@pytest.mark.asyncio
async def test_greenhouse_initialization():
    source = GreenhouseSource(companies=["phonepe"])
    assert source.name == "Greenhouse"
    assert source.companies == ["phonepe"]

@pytest.mark.asyncio
async def test_greenhouse_fetch_jobs_empty():
    source = GreenhouseSource(companies=["emptyco"])
    
    class MockResponse:
        status = 200
        async def json(self): return {"jobs": []}
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc_val, exc_tb): pass

    class MockSession:
        def get(self, url, **kwargs): return MockResponse()

    jobs = await source.fetch_jobs(MockSession())
    assert len(jobs) == 0

@pytest.mark.asyncio
async def test_greenhouse_fetch_jobs_success():
    source = GreenhouseSource(companies=["phonepe"])
    
    mock_data = {
        "jobs": [{
            "title": "Backend Engineer",
            "absolute_url": "https://boards-api.greenhouse.io/phonepe/123",
            "content": "<p>We are looking for a <strong>Backend Engineer</strong> &amp; developer.</p>",
            "location": {
                "name": "Bangalore, India"
            }
        }]
    }

    class MockResponse:
        status = 200
        async def json(self): return mock_data
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc_val, exc_tb): pass

    class MockSession:
        def get(self, url, **kwargs): 
            assert "?content=true" in url
            return MockResponse()

    jobs = await source.fetch_jobs(MockSession())
    assert len(jobs) == 1
    
    job = jobs[0]
    assert job.title == "Backend Engineer"
    assert job.company == "Phonepe"
    assert job.location == "Bangalore, India"
    assert job.url == "https://boards-api.greenhouse.io/phonepe/123"
    assert job.description == "We are looking for a Backend Engineer & developer."

@pytest.mark.asyncio
async def test_greenhouse_fetch_jobs_http_error():
    source = GreenhouseSource(companies=["errorco"])
    
    class MockResponse:
        status = 404
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc_val, exc_tb): pass

    class MockSession:
        def get(self, url, **kwargs): return MockResponse()

    jobs = await source.fetch_jobs(MockSession())
    assert len(jobs) == 0

@pytest.mark.asyncio
async def test_greenhouse_fetch_jobs_missing_fields():
    source = GreenhouseSource(companies=["testco"])
    
    mock_data = {
        "jobs": [{
            "title": "Designer"
            # Missing location, content, absolute_url
        }]
    }

    class MockResponse:
        status = 200
        async def json(self): return mock_data
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc_val, exc_tb): pass

    class MockSession:
        def get(self, url, **kwargs): return MockResponse()

    jobs = await source.fetch_jobs(MockSession())
    assert len(jobs) == 1
    
    job = jobs[0]
    assert job.title == "Designer"
    assert job.location == "Unknown"
    assert job.url == ""
    assert job.description == ""

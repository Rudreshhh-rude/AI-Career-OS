import pytest
from app.sources.lever import LeverSource

@pytest.mark.asyncio
async def test_lever_initialization():
    source = LeverSource(companies=["paytm"])
    assert source.name == "Lever"
    assert source.companies == ["paytm"]

@pytest.mark.asyncio
async def test_lever_fetch_jobs_empty():
    source = LeverSource(companies=["emptyco"])
    
    class MockResponse:
        status = 200
        async def json(self): return []
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc_val, exc_tb): pass

    class MockSession:
        def get(self, url, **kwargs): return MockResponse()

    jobs = await source.fetch_jobs(MockSession())
    assert len(jobs) == 0

@pytest.mark.asyncio
async def test_lever_fetch_jobs_success():
    source = LeverSource(companies=["paytm"])
    
    mock_data = [{
        "text": "Software Engineer",
        "hostedUrl": "https://jobs.lever.co/paytm/123",
        "descriptionPlain": "Job description here.",
        "categories": {
            "location": "India",
            "commitment": "Full-time"
        }
    }]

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
    assert job.title == "Software Engineer"
    assert job.company == "Paytm"
    assert job.location == "India"
    assert job.url == "https://jobs.lever.co/paytm/123"
    assert job.description == "Job description here."
    assert job.employment_type == "Full-time"

@pytest.mark.asyncio
async def test_lever_fetch_jobs_http_error():
    source = LeverSource(companies=["errorco"])
    
    class MockResponse:
        status = 404
        async def __aenter__(self): return self
        async def __aexit__(self, exc_type, exc_val, exc_tb): pass

    class MockSession:
        def get(self, url, **kwargs): return MockResponse()

    jobs = await source.fetch_jobs(MockSession())
    assert len(jobs) == 0

@pytest.mark.asyncio
async def test_lever_fetch_jobs_missing_fields():
    source = LeverSource(companies=["testco"])
    
    mock_data = [{
        "text": "Designer"
        # Missing categories, url, description
    }]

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
    assert job.employment_type == ""

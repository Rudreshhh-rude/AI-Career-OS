import pytest
from unittest.mock import patch, MagicMock
from app.sources.internshala import InternshalaSource
from app.models import Job

MOCK_HTML = """
<html>
<body>
    <div class="individual_internship" employment_type="internship">
        <div class="company_and_premium">
            <h2 class="job-internship-name">
                <a class="job-title-href" href="/internship/detail/software-engineer-intern">Software Engineer Intern</a>
            </h2>
            <p class="company-name">TechCorp India</p>
        </div>
        <div class="individual_internship_details">
            <div class="locations">Bangalore</div>
            <div class="stipend">₹ 20,000 /month</div>
        </div>
    </div>
    <div class="individual_internship" employment_type="job">
        <div class="company_and_premium">
            <h2 class="job-internship-name">
                <a class="job-title-href" href="/job/detail/remote-data-scientist">Data Scientist</a>
            </h2>
            <p class="company-name">DataGen</p>
        </div>
        <div class="individual_internship_details">
            <div class="locations">Work From Home</div>
            <div class="stipend">₹ 10 LPA</div>
        </div>
    </div>
    <!-- Malformed / Incomplete -->
    <div class="individual_internship" employment_type="internship">
        <div class="company_and_premium">
            <h2 class="job-internship-name">
                <!-- Missing link and title -->
            </h2>
        </div>
    </div>
    <!-- Already filled / Inactive -->
    <div class="individual_internship is_active" employment_type="internship">
        <div class="company_and_premium">
            <h2 class="job-internship-name">
                <a class="job-title-href" href="/job/inactive">Inactive Job</a>
            </h2>
        </div>
    </div>
</body>
</html>
"""

@pytest.mark.asyncio
async def test_internshala_parsing_and_normalization():
    source = InternshalaSource()
    
    with patch.object(source, '_fetch_html', return_value=MOCK_HTML) as mock_fetch:
        # Pass a dummy session
        jobs = await source.fetch_jobs(session=MagicMock())
        
        # We have 2 URLs to fetch by default, so it returns 2 x 2 jobs = 4 jobs
        assert len(jobs) == 4
        
        # Check Job 1 from URL 1
        job1 = jobs[0]
        assert isinstance(job1, Job)
        assert job1.title == "Software Engineer Intern"
        assert job1.company == "TechCorp India"
        assert job1.location == "Bangalore"
        assert job1.url == "https://internshala.com/internship/detail/software-engineer-intern"
        assert job1.salary == "₹ 20,000 /month"
        assert job1.employment_type == "internship"
        assert job1.source == "Internshala"
        assert job1.fresher_friendly is False  # Not hardcoded
        assert job1.eligible_2028 is False     # Not hardcoded

        # Check Job 2 from URL 1
        job2 = jobs[1]
        assert job2.title == "Data Scientist"
        assert job2.company == "DataGen"
        assert job2.location == "Remote"  # "Work From Home" stripped nicely
        assert job2.url == "https://internshala.com/job/detail/remote-data-scientist"
        assert job2.salary == "₹ 10 LPA"
        assert job2.employment_type == "job"

@pytest.mark.asyncio
async def test_internshala_failure_handling():
    source = InternshalaSource()
    
    # Simulate network failure / exception
    with patch.object(source, '_fetch_html', side_effect=Exception("Network Error")):
        jobs = await source.fetch_jobs(session=MagicMock())
        assert jobs == []  # Gracefully returns empty list

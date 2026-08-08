import sys
import os

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.models import Job
from app.ranking.scorer import JobScorer

def test_scoring():
    scorer = JobScorer()
    
    # 1. 1+ year required is penalized
    job_1yr = Job(
        title="Software Engineer", company="StartupX", url="http", location="Remote", source="YC",
        description="We are looking for a Software Engineer. 1+ years of professional experience required."
    )
    scorer.score(job_1yr)
    print(f"1+ yr SWE rank: {job_1yr.pre_ai_rank}")
    assert job_1yr.pre_ai_rank < 0, "1+ year required should be penalized"

    # 2. 2 years minimum is penalized
    job_2yr = Job(
        title="Software Engineer", company="StartupX", url="http", location="Remote", source="YC",
        description="We are looking for a Software Engineer. Minimum 2 years of work experience."
    )
    scorer.score(job_2yr)
    print(f"2 yr min SWE rank: {job_2yr.pre_ai_rank}")
    assert job_2yr.pre_ai_rank < 0, "2 years minimum should be penalized"
    
    # 3. 2 years preferred is NOT penalized
    job_pref = Job(
        title="Software Engineer", company="StartupX", url="http", location="Remote", source="YC",
        description="We are looking for a Software Engineer. 2+ years of professional experience preferred."
    )
    scorer.score(job_pref)
    print(f"Preferred 2 yr SWE rank: {job_pref.pre_ai_rank}")
    assert job_pref.pre_ai_rank > 0, "Preferred experience should not be penalized"
    
    # 4. Academic experience is NOT penalized
    job_acad = Job(
        title="Software Engineer", company="StartupX", url="http", location="Remote", source="YC",
        description="We are looking for a Software Engineer. 1+ years of academic experience required."
    )
    scorer.score(job_acad)
    print(f"Academic 1 yr SWE rank: {job_acad.pre_ai_rank}")
    assert job_acad.pre_ai_rank > 0, "Academic experience should not be penalized"

    # 5. Non-technical roles are penalized
    job_sales = Job(
        title="Account Executive", company="StartupX", url="http", location="Remote", source="YC",
        description="We are looking for an Account Executive. You will sell Python GenAI solutions."
    )
    scorer.score(job_sales)
    print(f"Sales rank: {job_sales.pre_ai_rank}")
    assert job_sales.pre_ai_rank < 0, "Non-technical titles should be penalized"

    # 6. Technical Support / Field Engineer is NOT penalized
    job_field = Job(
        title="Field Engineer", company="StartupX", url="http", location="Remote", source="YC",
        description="We are looking for a Field Engineer to deploy Python GenAI solutions."
    )
    scorer.score(job_field)
    print(f"Field Eng rank: {job_field.pre_ai_rank}")
    assert job_field.pre_ai_rank > 0, "Technical field roles should not be penalized"
    
    # 7. Customer Support (non-technical) IS penalized
    job_support = Job(
        title="Customer Support", company="StartupX", url="http", location="Remote", source="YC",
        description="We are looking for Customer Support to handle GenAI tickets."
    )
    scorer.score(job_support)
    print(f"Customer Support rank: {job_support.pre_ai_rank}")
    assert job_support.pre_ai_rank < 0, "Customer Support title should be penalized"

    print("\nAll new tests passed!")

if __name__ == "__main__":
    test_scoring()

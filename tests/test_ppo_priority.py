import pytest
from app.models import Job
from app.ranking.scorer import JobScorer

def test_classify_ppo_signal():
    scorer = JobScorer()

    # Explicit PPO
    res, evidence = scorer.classify_ppo_signal("We offer an internship-to-full-time role for the right candidate.")
    assert res == "Explicit PPO"
    assert evidence == "internship-to-full-time"

    res, evidence = scorer.classify_ppo_signal("High chance of a pre-placement opportunity (PPO).")
    assert res == "Explicit PPO"
    assert "ppo" in evidence.lower() or "pre-placement opportunity" in evidence.lower()

    # Possible
    res, evidence = scorer.classify_ppo_signal("There is a potential full-time conversion after this internship.")
    assert res == "Possible"
    assert evidence == "potential full-time conversion"

    # Unknown
    res, evidence = scorer.classify_ppo_signal("Just a regular internship, learn lots of things.")
    assert res == "Unknown"
    assert evidence == ""

def test_classify_company_signal():
    scorer = JobScorer()
    
    # We pass the real tiers fetched from config internally, so we don't pass them in the test.
    # But the method accepts them. Let's pass the mock ones.
    tiers = {
        "tier1": ["OpenAI", "Anthropic"],
        "tier2": ["Cohere"],
        "tier3": ["NVIDIA"]
    }

    assert scorer.classify_company_signal("openai", False, tiers) == "Established"
    assert scorer.classify_company_signal("cohere", False, tiers) == "Established"
    
    assert scorer.classify_company_signal("unknown startup", True, tiers) == "Recognized Startup"
    
    assert scorer.classify_company_signal("random corp", False, tiers) == "Unknown"

def test_career_priority_calculation():
    scorer = JobScorer()
    
    job_good_tech_startup = Job(
        title="AI Engineer Intern",
        company="YC Startup",
        location="Remote",
        url="https://yc.com/job",
        source="yc",
        description="We offer an internship-to-full-time role working on GenAI."
    )
    
    # AI Engineer (+60), intern (+40), Remote (+10), AI keyword (+), Startup (+5)
    # pre_ai_rank should be high.
    
    scored_job = scorer.score(job_good_tech_startup)
    
    assert scored_job.company_signal == "Recognized Startup"
    assert scored_job.ppo_signal == "Explicit PPO"
    
    # career_priority = pre_ai_rank + company_bonus (10) + ppo_bonus (40)
    assert scored_job.career_priority == scored_job.pre_ai_rank + 10 + 40
    
    # pre_ai_rank should still be preserved
    assert scored_job.pre_ai_rank > 0

    job_bad_role_big_company = Job(
        title="HR Manager",
        company="OpenAI",
        location="Remote",
        url="https://openai.com/job",
        source="openai careers",
        description="We are looking for a senior HR manager. No conversion mentioned."
    )
    
    scored_bad = scorer.score(job_bad_role_big_company)
    assert scored_bad.company_signal == "Established"
    assert scored_bad.ppo_signal == "Unknown"
    
    # Career priority should be much lower than the intern role despite Google being Established
    # HR Manager has massive penalty (-150 for non-tech title, senior exp penalty, etc)
    assert scored_bad.pre_ai_rank < 0
    assert scored_bad.career_priority == scored_bad.pre_ai_rank + 15
    
    assert scored_job.career_priority > scored_bad.career_priority

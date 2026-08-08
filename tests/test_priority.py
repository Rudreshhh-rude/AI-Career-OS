import pytest
from app.models import Job
from app.ranking.priority import PriorityCalculator

def test_priority_calculation():
    calc = PriorityCalculator()
    
    # Helper to create a base job
    def make_job(match_score=0, eligible_2028=True, salary=None, tier="None", comp="Medium", lv=50, effort="Standard", rec_tier="Unknown"):
        j = Job(
            title="Software Engineer",
            company="TestCo",
            location="Remote",
            url="http",
            description="test",
            source="Test"
        )
        j.match_score = match_score
        j.eligible_2028 = eligible_2028
        j.salary = salary
        j.recommendation_tier = rec_tier
        j.is_startup = False
        j.india_eligible = False
        j.intelligence = {
            "competition_level": comp,
            "learning_value": lv,
            "application_effort": effort
        }
        j.company = tier
        return j
    
    # Fake tiers for testing
    calc.tiers = {
        "tier1": ["Tier 1 Co"],
        "tier2": ["Tier 2 Co"],
        "tier3": ["Tier 3 Co"]
    }

    # A. Strong job: 90 match + Strong tier (+15) + Low comp (+5) = 110 → capped at 100
    j_a = make_job(match_score=90, comp="Low", tier="Normal Co", rec_tier="Strong")
    assert calc.calculate(j_a) == 100

    # B. Good job: 85 match + Good tier (+8) + Tier1 Co (+5) + Salary (+2) + Low comp (+5) = 105 → capped at 100
    j_b = make_job(match_score=85, comp="Low", tier="Tier 1 Co", salary="$100k", rec_tier="Good")
    assert calc.calculate(j_b) == 100

    # C. Good job without extras: 70 match + Good (+8) + Tier1 (+5) = 83 → < 90
    j_c = make_job(match_score=70, tier="Tier 1 Co", rec_tier="Good")
    score_c = calc.calculate(j_c)
    assert 75 <= score_c <= 90  # Should not be absurdly high

    # D. LOW match_score + Possible tier — must NOT be 0 (no hard gate)
    # 50 match + Possible (+2) + Tier1 (+5) + Salary (+2) + Low comp (+5) = 64
    j_d = make_job(match_score=50, comp="Low", tier="Tier 1 Co", salary="$100k", rec_tier="Possible")
    assert calc.calculate(j_d) > 0, "Possible job with match=50 must not be hard-gated to 0"

    # E. eligible_2028 = False → reduced (not zeroed)
    j_e = make_job(match_score=95, eligible_2028=False, rec_tier="Unknown")
    # 95 + Unknown(-5) - not2028(-25) = 65 (still > 0)
    assert calc.calculate(j_e) > 0, "Not-2028 job must not be hard-gated to 0"
    assert calc.calculate(j_e) < 80, "Not-2028 job must be penalized significantly"

    # F. High/Very High competition must LOWER priority
    j_f_high = make_job(match_score=80, comp="High", rec_tier="Good")
    j_f_low = make_job(match_score=80, comp="Low", rec_tier="Good")
    assert calc.calculate(j_f_low) > calc.calculate(j_f_high), "Low competition must outscore high competition"

    j_f_vhigh = make_job(match_score=80, comp="Very High", rec_tier="Good")
    assert calc.calculate(j_f_vhigh) < calc.calculate(j_f_high), "Very High comp must score lower than High comp"

    # G. Salary bonus
    j_g_nosal = make_job(match_score=80, rec_tier="Good")
    j_g_sal = make_job(match_score=80, salary="$100k", rec_tier="Good")
    assert calc.calculate(j_g_sal) > calc.calculate(j_g_nosal), "Salary mention must add priority"

    # H. Reject tier → significantly lower than Good
    j_good = make_job(match_score=80, rec_tier="Good")
    j_reject = make_job(match_score=80, rec_tier="Reject")
    assert calc.calculate(j_good) > calc.calculate(j_reject), "Reject tier must score lower than Good"

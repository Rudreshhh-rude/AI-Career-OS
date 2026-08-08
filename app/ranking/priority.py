from app.config.manager import config

class PriorityCalculator:
    def __init__(self):
        profile_data = config.load("profile.yaml")
        self.tiers = profile_data.get("priority_companies", {})

    def calculate(self, job):
        match_score = getattr(job, "match_score", 0)
        tier = getattr(job, "recommendation_tier", "Unknown")

        # Base priority derived from match_score — no hard gate
        # Possible jobs still get a useful priority score
        priority = float(match_score)

        # Tier multiplier — AI's recommendation is the primary signal
        tier_bonus = {
            "Strong": 15,
            "Good": 8,
            "Possible": 2,
            "Reject": -20,
            "Unknown": -5,
        }
        priority += tier_bonus.get(tier, 0)

        # 2028 eligibility — reduce but don't zero out for immediate roles
        if getattr(job, "eligible_2028", True) is False:
            priority -= 25

        intelligence = getattr(job, "intelligence", {})
        
        # Learning Value
        learning_value = intelligence.get("learning_value", 50) if isinstance(intelligence, dict) else getattr(intelligence, "learning_value", 50)
        if learning_value > 80:
            priority += 3
        elif learning_value > 60:
            priority += 1
            
        # Competition
        comp_level = (intelligence.get("competition_level", "Medium") if isinstance(intelligence, dict) else getattr(intelligence, "competition_level", "Medium")).lower()
        if "very high" in comp_level:
            priority -= 8
        elif "high" in comp_level:
            priority -= 5
        elif "low" in comp_level:
            priority += 5
            
        # Company Tier
        from app.utils.text import normalize_company_name
        company_slug = normalize_company_name(job.company)
        if any(normalize_company_name(t1) == company_slug for t1 in self.tiers.get("tier1", [])):
            priority += 5
        elif any(normalize_company_name(t2) == company_slug for t2 in self.tiers.get("tier2", [])):
            priority += 3
        elif any(normalize_company_name(t3) == company_slug for t3 in self.tiers.get("tier3", [])):
            priority += 1
            
        # Salary
        if job.salary and len(job.salary) > 2:
            priority += 2
            
        # Effort
        effort = (intelligence.get("application_effort", "Standard") if isinstance(intelligence, dict) else getattr(intelligence, "application_effort", "Standard")).lower()
        if "easy" in effort:
            priority += 2
        elif "high" in effort:
            priority -= 5

        # India eligible bonus
        if getattr(job, "india_eligible", False):
            priority += 3

        # Startup bonus
        if getattr(job, "is_startup", False):
            priority += 2
            
        return int(max(0, min(priority, 100)))

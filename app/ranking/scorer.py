from app.config.settings import settings
import re
from app.config.manager import config

keywords = config.load(
    "keywords.yaml"
)

class JobScorer:


    def score(self, job):

        text = (
            job.title +
            " " +
            job.description
        ).lower()


        score = 0
        
        # Company Tiers
        profile_data = config.load("profile.yaml")
        tiers = profile_data.get("priority_companies", {})
        
        from app.utils.text import normalize_company_name
        company_slug = normalize_company_name(job.company)
        
        for t1 in tiers.get("tier1", []):
            if normalize_company_name(t1) == company_slug:
                score += 20
                break
        else:
            for t2 in tiers.get("tier2", []):
                if normalize_company_name(t2) == company_slug:
                    score += 10
                    break
            else:
                for t3 in tiers.get("tier3", []):
                    if normalize_company_name(t3) == company_slug:
                        score += 5
                        break

        # Check if startup
        startups_cfg = config.load("startups.yaml") or {}
        startup_list = [s.get("company", "") for s in startups_cfg.get("startups", [])]
        
        is_startup = False
        if "yc" in job.source.lower():
            is_startup = True
        elif company_slug in [normalize_company_name(s) for s in startup_list]:
            is_startup = True
            
        job.is_startup = is_startup
        
        if is_startup:
            score += 5

        # Internship signals — cumulative (no break)
        internship_words = keywords["matching"]["positive"]["fresher"]
        for word in internship_words:
            if re.search(rf"\b{re.escape(word)}\b", text):
                score += 5

        # AI/ML relevance — cumulative (no break)
        ai_words = keywords["matching"]["positive"]["ai"]
        for word in ai_words:
            if re.search(rf"\b{re.escape(word)}\b", text):
                score += 5

        # Development relevance — cumulative (no break)
        coding_words = keywords["matching"]["positive"]["development"]
        for word in coding_words:
            if re.search(rf"\b{re.escape(word)}\b", text):
                score += 3

        # Hardware/ECE relevance — cumulative (no break)
        hw_words = keywords["matching"]["positive"]["hardware_ece"]
        for word in hw_words:
            if re.search(rf"\b{re.escape(word)}\b", text):
                score += 3

        # Research signals — cumulative
        research_words = keywords["matching"]["positive"]["research"]
        for word in research_words:
            if re.search(rf"\b{re.escape(word)}\b", text):
                score += 4

        # Remote advantage
        remote_words = ["remote", "work from anywhere", "worldwide"]
        for word in remote_words:
            if re.search(rf"\b{re.escape(word)}\b", text):
                score += 10
                break

        # India-friendly
        if re.search(r"\bindia\b", text):
            score += 10

        # Salary/stipend mentioned
        salary_words = ["stipend", "salary", "paid", "$", "₹"]
        for word in salary_words:
            # We don't use \b for symbols like $ or ₹
            if word in ["$", "₹"]:
                if word in text:
                    score += 5
                    break
            else:
                if re.search(rf"\b{re.escape(word)}\b", text):
                    score += 5
                    break


        job.quality_score = min(score, 100)
        
        # ─────────────────────────────────────────────────────────────
        # Pre-AI Rank Logic (Determines AI Analysis Budget Selection)
        #
        # Philosophy: Estimate "how valuable is it to spend an AI call on this job?"
        # Uses cumulative signals. Negative signals penalize but don't eliminate.
        # Final reject decisions are made by the AI, not the ranker.
        # ─────────────────────────────────────────────────────────────
        pre_ai_rank = 0
        
        # ── 1. Negative Signals (Senior/Lead/Manager) — Title only ──
        neg_exp_title = ["senior", "lead", "staff", "principal", "manager", "director", "head of", "vp", "vice president", "chief"]
        for word in neg_exp_title:
            if re.search(rf"\b{re.escape(word)}\b", job.title.lower()):
                pre_ai_rank -= 100
                break

        # ── 1b. Negative Signals (Non-Technical Roles) — Title only ──
        non_tech_title = ["sales", "account executive", "recruiter", "customer success", "customer support", "marketing", "hr", "human resources", "talent acquisition", "finance", "legal", "operations manager", "governance", "risk", "compliance", "grc", "business analyst", "program manager", "product manager"]
        for word in non_tech_title:
            if re.search(rf"\b{re.escape(word)}\b", job.title.lower()):
                pre_ai_rank -= 100
                break

        # ── 2. Experience requirement penalties ──
        desc_lower = job.description.lower()
        
        exp_heavy_penalty = [
            r"(?:5\+|6\+|7\+|8\+|9\+|10\+|10\+?)\s*(?:plus\s*)?years",
            r"minimum\s*(?:of\s*)?(?:5|6|7|8|9|10)\s*years",
            r"(?:5|6|7|8|9|10)\+?\s*years?\s*(?:of)?\s*(?:[a-z]+\s+){0,3}experience\s*required",
            r"at least\s*(?:5|6|7|8|9|10)\s*years\s*(?:of)?\s*(?:professional|industry|work)\s*experience",
        ]
        exp_medium_penalty = [
            r"(?:3\+|4\+)\s*(?:plus\s*)?years",
            r"minimum\s*(?:of\s*)?(?:3|4)\s*years",
            r"(?:3|4)\+?\s*years?\s*(?:of)?\s*(?:[a-z]+\s+){0,3}experience\s*required",
            r"at least\s*(?:3|4)\s*years\s*(?:of)?\s*(?:professional|industry|work)\s*experience",
        ]
        exp_light_penalty = [
            r"(?:1|2)\+?\s*years?\s*(?:of)?\s*(?:professional|industry|work)\s*experience(?:\s*required)?",
        ]
        
        def _has_exp_req(regexes, desc_lower):
            """Return True if any regex matches and is NOT in a 'preferred' context."""
            for reg in regexes:
                match = re.search(reg, desc_lower)
                if match:
                    context_window = desc_lower[max(0, match.start() - 80):match.end() + 80]
                    # If clearly in a "preferred"/"nice to have" context, skip the penalty
                    if re.search(r"(?:preferred|nice to have|bonus|ideally|plus if|optional)", context_window):
                        continue
                    # If explicitly academic/project/internship experience, skip
                    if re.search(r"(?:academic|project|internship|university|research)\s*experience", context_window):
                        continue
                    return True
            return False
        
        if _has_exp_req(exp_heavy_penalty, desc_lower):
            pre_ai_rank -= 200
        elif _has_exp_req(exp_medium_penalty, desc_lower):
            pre_ai_rank -= 80
        elif _has_exp_req(exp_light_penalty, desc_lower):
            pre_ai_rank -= 15

        # ── 3. Strong positive: Intern / New Grad / Student — cumulative ──
        strong_pos = [
            "intern", "internship", "ai intern", "ml intern", "research intern",
            "new grad", "new graduate", "student developer", "2028", "2027", "2026",
            "summer program", "campus hire", "student program"
        ]
        med_pos = ["early career", "entry level", "entry-level", "graduate", "0-1 years", "0-2 years", "fresher", "trainee"]
        
        for word in strong_pos:
            if re.search(rf"\b{re.escape(word)}\b", text):
                pre_ai_rank += 40  # Cumulative: multiple intern signals stack

        for word in med_pos:
            if re.search(rf"\b{re.escape(word)}\b", text):
                pre_ai_rank += 20  # Cumulative

        # ── 4. AI/ML relevance boost — cumulative ──
        ai_keywords = keywords["matching"]["positive"]["ai"]
        ai_hit_count = 0
        for word in ai_keywords:
            if re.search(rf"\b{re.escape(word)}\b", text):
                ai_hit_count += 1
        # Scale: 1 hit=5, 2 hits=9, 3 hits=12, 4+ hits=15 (diminishing returns)
        if ai_hit_count >= 4:
            pre_ai_rank += 15
        elif ai_hit_count == 3:
            pre_ai_rank += 12
        elif ai_hit_count == 2:
            pre_ai_rank += 9
        elif ai_hit_count == 1:
            pre_ai_rank += 5

        # ── 5. SWE/Development relevance boost — cumulative ──
        dev_keywords = keywords["matching"]["positive"]["development"]
        dev_hit_count = 0
        for word in dev_keywords:
            if re.search(rf"\b{re.escape(word)}\b", text):
                dev_hit_count += 1
        if dev_hit_count >= 4:
            pre_ai_rank += 10
        elif dev_hit_count >= 2:
            pre_ai_rank += 6
        elif dev_hit_count == 1:
            pre_ai_rank += 3

        # ── 6. ECE/Hardware relevance boost — cumulative ──
        hw_keywords = keywords["matching"]["positive"]["hardware_ece"]
        hw_hit_count = 0
        for word in hw_keywords:
            if re.search(rf"\b{re.escape(word)}\b", text):
                hw_hit_count += 1
        if hw_hit_count >= 3:
            pre_ai_rank += 12
        elif hw_hit_count >= 1:
            pre_ai_rank += 6

        # ── 7. Research signal boost ──
        research_keywords = keywords["matching"]["positive"]["research"]
        for word in research_keywords:
            if re.search(rf"\b{re.escape(word)}\b", text):
                pre_ai_rank += 8
                break  # One hit enough for research signal; prevents double counting "research intern" twice

        # ── 8. India signal — included in pre_ai_rank ──
        if re.search(r"\bindia\b", text):
            pre_ai_rank += 10
        if re.search(r"\bbengaluru\b|\bbangalore\b|\bhyderabad\b|\bmumbai\b|\bpune\b|\bnoida\b|\bgurgaon\b|\bchennai\b|\bkolkata\b|\bdelhi\b", text):
            pre_ai_rank += 8

        # ── 9. Remote signal — included in pre_ai_rank ──
        if re.search(r"\bremote\b", text):
            pre_ai_rank += 8
        if re.search(r"\bwork from anywhere\b|\bworldwide\b|\bglobal\b", text):
            pre_ai_rank += 5

        # ── 10. Company Tier Tie-Breaker ──
        for t1 in tiers.get("tier1", []):
            if normalize_company_name(t1) == company_slug:
                pre_ai_rank += 5
                break
        else:
            for t2 in tiers.get("tier2", []):
                if normalize_company_name(t2) == company_slug:
                    pre_ai_rank += 3
                    break
                    
        if job.is_startup:
            pre_ai_rank += 5

        # ── 11. Salary/stipend mention (small positive) ──
        if re.search(r"\bstipend\b|\bfellowship\b", text):
            pre_ai_rank += 3
                    
        job.pre_ai_rank = pre_ai_rank

        return job
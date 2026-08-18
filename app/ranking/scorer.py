from app.config.settings import settings
import re
from app.config.manager import config

keywords = config.load(
    "keywords.yaml"
)

from app.ranking.eligibility import is_explicitly_non_india

class JobScorer:

    def classify_location(self, location: str, full_text: str):
        loc = (location or "").lower()
        full_text = full_text.lower()
        
        is_remote = bool(re.search(r"\bremote\b|\bwork from anywhere\b|\bwork from home\b", loc + " " + full_text))
        work_mode = "Remote" if is_remote else ("Hybrid" if "hybrid" in loc else "On-site" if loc else "Unknown")
        
        # India detection
        is_india = bool(re.search(r"\bindia\b|\bbengaluru\b|\bbangalore\b|\bhyderabad\b|\bmumbai\b|\bpune\b|\bnoida\b|\bgurgaon\b|\bgurugram\b|\bchennai\b|\bkolkata\b|\bdelhi\b|\bncr\b", loc))
        
        if is_india:
            loc_type = "Remote-India" if is_remote else "India"
        else:
            # Check US
            is_us = bool(re.search(r"\bunited states\b|\bus\b|\busa\b|\bsan francisco\b|\bnew york\b|\bcalifornia\b|\bseattle\b|\baustin\b|\bboston\b", loc))
            # Check Europe
            is_eu = bool(re.search(r"\beurope\b|\buk\b|\bunited kingdom\b|\blondon\b|\bgermany\b|\bberlin\b|\bfrance\b|\bparis\b|\bireland\b|\bdublin\b", loc))
            
            if not loc and not is_remote:
                loc_type = "Unknown"
            elif is_remote and (not is_us and not is_eu and ("worldwide" in full_text or "anywhere" in loc or "remote-global" in loc)):
                loc_type = "Remote-Global"
            elif is_us:
                loc_type = "US"
            elif is_eu:
                loc_type = "Europe"
            else:
                loc_type = "Other"
                if not loc:
                    loc_type = "Unknown"
            
        # India eligible logic
        is_non_india = is_explicitly_non_india(location, full_text)

        if loc_type in ["India", "Remote-India", "Remote-Global"]:
            india_eligible = True
        elif is_non_india:
            india_eligible = False
        else:
            # Captures generic "Remote", "Other", and blank locations without explicit constraints
            india_eligible = None
            
        return loc_type, work_mode, india_eligible

    def classify_company_signal(self, company_slug: str, is_startup: bool, tiers: dict, text: str):
        from app.utils.text import normalize_company_name
        
        # Check if Established
        for tier in ["tier1", "tier2", "tier3"]:
            for t in tiers.get(tier, []):
                if normalize_company_name(t) == company_slug:
                    return "Established"
                    
        # Check if Startup. We don't default to Early-Stage Startup for unknown companies.
        if is_startup:
            return "Recognized Startup"
            
        text_lower = text.lower()
        if re.search(r"\bearly-stage startup\b|\bseed stage\b|\bseries a\b|\bpre-seed\b", text_lower):
            return "Early-Stage Startup"
            
        return "Unknown"

    def classify_noc(self, company_signal: str, text: str):
        if company_signal == "Established":
            return "High"
        if company_signal == "Recognized Startup":
            return "Medium"
        
        text_lower = text.lower()
        if re.search(r"\bnoc\b|\bno objection certificate\b|\bcollege noc\b", text_lower):
            return "Medium"
            
        if company_signal == "Early-Stage Startup":
            return "Low"
        return "Unknown"

    def classify_duration(self, text: str):
        text_lower = text.lower()
        if re.search(r"\b(7|8|9|10|11|12)\s*months?\b|\b1\s*year\b", text_lower):
            return "Long (6+ months)"
        if re.search(r"\b(4|5|6)\s*months?\b|\b(16|20|24)\s*weeks?\b|\bsemester\s*internship\b", text_lower):
            return "Strong (3-6 months)"
        if re.search(r"\b(2|3)\s*months?\b|\b(8|10|12)\s*weeks?\b|\bsummer\s*internship\b", text_lower):
            return "Standard (2-3 months)"
        if re.search(r"\b1\s*month\b|\b(4|6)\s*weeks?\b", text_lower):
            return "Short (<2 months)"
        return "Unknown"

    def classify_timeline_fit(self, text: str):
        text_lower = text.lower()
        if re.search(r"\b2025\b|\b2026\b|\bimmediate\b|\burgent\b", text_lower):
            return "High"
        if re.search(r"\b2027\b", text_lower):
            return "Medium"
        if re.search(r"\b2024\b|\b2023\b", text_lower):
            return "Low"
        return "Unknown"

    def classify_stipend(self, salary_text: str, desc_text: str):
        text = (salary_text + " " + desc_text).lower()
        matches = re.finditer(r"(?:₹|rs\.?|inr)\s*([\d,]+)(?:k)?\b|\b([\d,]+)(?:k)?\s*(?:inr|rs)\b", text)
        max_val = 0
        for match in matches:
            val_str = match.group(1) or match.group(2)
            if not val_str: continue
            clean_str = val_str.replace(",", "")
            if not clean_str: continue
            val = int(clean_str)
            is_k = 'k' in match.group(0)
            if is_k and val < 1000:
                val *= 1000
            if val > 100000:
                val = val // 12
            if val > max_val:
                max_val = val
                
        if max_val >= 30000:
            return "Both Semesters (₹30k+)"
        elif max_val >= 10000:
            return "One Semester (₹10k-29k)"
        elif max_val > 0:
            return "Below Threshold (<₹10k)"
        return "Unknown"

    def classify_ppo_signal(self, text: str):
        text = text.lower()
        
        explicit_patterns = [
            r"\binternship-to-full-time\b",
            r"\binternship to full-time\b",
            r"\bppo\b",
            r"\bpre-placement opportunity\b",
            r"\bconversion to full-time\b",
            r"\bconversion to full time\b",
            r"\breturn offer\b",
            r"\bintern to fte\b"
        ]
        
        possible_patterns = [
            r"\bpotential full-time conversion\b",
            r"\bpotential full time conversion\b",
            r"\bopportunity to join full-time\b",
            r"\bopportunity to join full time\b",
            r"\bbased on performance\b"
        ]
        
        for p in explicit_patterns:
            match = re.search(p, text)
            if match:
                return "Explicit PPO", match.group(0)
                
        for p in possible_patterns:
            match = re.search(p, text)
            if match:
                return "Possible", match.group(0)
                
        if len(text) > 100:
            return "No Evidence", ""
        return "Unknown", ""

    def classify_category(self, title_lower: str, text: str, is_startup: bool):
        categories = []
        
        # AI/ML - Exclude non-technical roles like Sales, Marketing, Account Executive, Business Development, Product Sales
        aiml_match = bool(re.search(r"\bai\b|\bml\b|\bmachine learning\b|\bgenai\b|\bgenerative ai\b|\bllm\b|\bcomputer vision\b|\bnlp\b|\bdata scientist\b", title_lower))
        sales_non_tech_match = bool(re.search(r"\b(account executive|sales|marketing|business development|bizdev|account manager|product sales|recruiter|recruiting|talent acquisition)\b", title_lower))
        if aiml_match and not sales_non_tech_match:
            categories.append("AI/ML")
            
        # SWE - Exclude DevRel/Advocate/Experience/Marketing
        swe_match = bool(re.search(r"\bsoftware\b|\bbackend\b|\bfrontend\b|\bfull stack\b|\bfull-stack\b|\bdeveloper\b|\bsre\b|\bdevops\b|\bdata engineer\b", title_lower))
        devrel_match = bool(re.search(r"\bdeveloper (relations|advocate|experience|marketing)\b", title_lower))
        if swe_match and not devrel_match:
            categories.append("SWE")
            
        # Research
        if bool(re.search(r"\bresearch\b|\bapplied scientist\b", title_lower)):
            categories.append("Research")
            
        # Embedded/ECE - Require genuine embedded/hardware signals in title or description
        # Do not classify generic software/AI roles (e.g. Forward Deployed Engineer, Applied AI / Software Engineer, Applied AI) as Embedded/ECE
        hw_title_match = bool(re.search(r"\b(embedded|firmware|hardware|ece|asic|fpga|rtl|vlsi|soc|circuit|board|microcontroller|pcb|rf|semiconductor|silicon|robotics|dsp|verilog|systemverilog|electronics|iot)\b", title_lower))
        generic_sw_ai_title = bool(re.search(r"\b(software|applied ai|forward deployed|backend|frontend|full stack|web developer|data engineer|devops|sre)\b", title_lower))
        hw_desc_match = bool(re.search(r"\b(embedded systems|embedded software|firmware engineer|firmware development|fpga engineer|verilog|systemverilog|microcontroller|pcb design|rtos|arm cortex|vlsi design|hardware engineer)\b", text))
        if hw_title_match or (hw_desc_match and not generic_sw_ai_title):
            categories.append("Embedded/ECE")
            
        # Internship
        if bool(re.search(r"\bintern(ship)?\b|\bco-?op\b", title_lower)):
            categories.append("Internship")
            
        # New Grad
        # Exclude management/senior titles, pure internships (unless title explicitly has 'new grad'), and explicit non-2028 graduation cohorts (e.g. 2027 start)
        mgm_title = bool(re.search(r"\b(manager|management|director|vp|head|lead|principal|senior|sr\.?|chief)\b", title_lower))
        pure_intern_title = bool(re.search(r"\bintern(ship)?\b|\bco-?op\b", title_lower)) and not bool(re.search(r"\bnew grad(uate)?\b", title_lower))
        non_2028_year = bool(re.search(r"\b(class of 2025|class of 2026|class of 2027|2025 grad|2026 grad|2027 grad|2025 start|2026 start|2027 start|graduat(?:ing|e) in 2025|graduat(?:ing|e) in 2026|graduat(?:ing|e) in 2027)\b", title_lower + " " + text)) and not bool(re.search(r"\b2028\b", title_lower + " " + text))
        new_grad_match = bool(re.search(r"\bnew grad(uate)?\b|\bgraduate engineer\b|\bfresher\b|\buniversity graduate\b|\bcollege graduate\b", title_lower + " " + text))

        if new_grad_match and not mgm_title and not pure_intern_title and not non_2028_year:
            categories.append("New Grad")
            
        if is_startup:
            categories.append("Startup")
            
        return ", ".join(categories) if categories else "Unknown"

    def detect_experience(self, text: str):
        text = text.lower()
        
        # Avoid penalizing explicitly academic experience
        if re.search(r"professional experience is not required", text):
            return 0, "academic", "professional experience is not required"
        if re.search(r"(?:academic|project|coursework)\s+(?:experience\s+)?(?:is\s+)?(?:acceptable|accepted)", text) or re.search(r"academic or project experience is acceptable", text):
            return 0, "academic", "academic experience accepted"

        # Look for various experience phrases
        # Matches: "3+ years", "3 years of experience", "at least 3 years", "minimum 3 years", "2-3 years", "3 years building"
        patterns = [
            r"(?:minimum|at least)?\s*(\d+)(?:\+|-(\d+))?\s*years?(?:\s+of)?\s+(?:professional|industry|relevant|work)?\s*experience",
            r"(?:minimum|at least)?\s*(\d+)(?:\+|-(\d+))?\s*years?\s+in\s+a\s+relevant\s+field",
            r"(?:minimum|at least)\s*(\d+)(?:\+|-(\d+))?\s*years?",
            r"(\d+)(?:\+|-(\d+))?\s*years?\s+building",
            r"(\d+)\s*-\s*(\d+)\s*years?(?:\s+of)?\s+experience",
            r"\(?\b(\d+)\s*(?:-|to)\s*(\d+)\s*years?\b\)?", # Matches "(3-5 years)"
            r"\b(\d+)\+?\s*years\s+of\b"
        ]
        
        years_req = -1
        req_type = "unknown"
        best_evidence = ""
        
        for p in patterns:
            for match in re.finditer(p, text):
                window_start = max(0, match.start() - 60)
                window_end = min(len(text), match.end() + 60)
                context = text[window_start:window_end]
                
                # Check for preferred signals in context
                is_pref = bool(re.search(r"\b(?:preferred|nice to have|nice-to-have|plus|bonus|ideally|would be a plus|preferred qualifications)\b", context))
                # Check for required signals
                is_req = bool(re.search(r"\b(?:required|must have|minimum|at least|required experience|you have|we require|qualifications)\b", context))
                
                # Default to required if no preferred signal is found, to be safe on typical phrasing
                current_type = "preferred" if is_pref else "required"
                
                years = int(match.group(1))
                # Update if this requires MORE years, or upgrades from unknown/preferred
                if req_type == "unknown" or \
                   (current_type == "required" and req_type != "required") or \
                   (current_type == req_type and years > years_req):
                    years_req = years
                    req_type = current_type
                    best_evidence = match.group(0)

        if years_req == -1:
            if re.search(r"\bintern(ship)?\b|\bnew grad(uate)?\b|\bgraduate engineer\b", text):
                return 0, "academic", "implicit early career"

        return years_req, req_type, best_evidence

    def score(self, job):

        text = (
            job.title +
            " " +
            job.description
        ).lower()


        score = 0
        
        # Company Tiers
        profile_data = config.load("profile.yaml")
        tiers = profile_data.get("candidate", {}).get("priority_companies", {})
        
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
        # ─────────────────────────────────────────────────────────────
        pre_ai_rank = 0
        job.score_breakdown = {}
        title_lower = (job.title or "").lower()
        desc_lower = (job.description or "").lower()
        text = (title_lower + " " + desc_lower)
        
        # ── 1. Negative Signals (Senior/Lead/Manager/Non-Tech) — Title only ──
        neg_exp_title = ["sr", "sr.", "senior", "lead", "staff", "principal", "manager", "director", "head of", "vp", "vice president", "chief", "manager,"]
        title_penalty = 0
        for word in neg_exp_title:
            if re.search(rf"\b{re.escape(word)}\b", title_lower):
                title_penalty -= 150
                break

        non_tech_title = [
            "sales", "account executive", "recruiter", "customer success", "customer support", 
            "marketing", "hr", "human resources", "talent acquisition", "finance", "legal", 
            "operations manager", "governance", "risk", "compliance", "grc", "business analyst", 
            "program manager", "product manager", "business development", "social media", 
            "content", "graphic design", "video editing", "administration", "telecalling", 
            "operations", "event", "pr", "public relations", "data entry", "executive assistant",
            "associate, business"
        ]
        for word in non_tech_title:
            if re.search(rf"\b{re.escape(word)}\b", title_lower):
                title_penalty -= 150
                break
        pre_ai_rank += title_penalty
        job.score_breakdown["title_penalty"] = title_penalty

        # ── 2. Robust Experience Detection & Penalties ──
        years_req, req_type, exp_evidence = self.detect_experience(title_lower + " " + desc_lower)
        
        # Check if title has explicit experience like (3-5 years) to ensure it gets caught
        for match in re.finditer(r"\(?\b(\d+)\s*(?:-|to)\s*(\d+)\s*years?\b\)?", title_lower):
            years_req = max(years_req, int(match.group(1)))
            req_type = "required"

        exp_penalty = 0
        
        if req_type == "required":
            if years_req == 0:
                exp_penalty = 0
            elif years_req == 1:
                exp_penalty = 0
            elif years_req == 2:
                exp_penalty = -40
            elif years_req >= 3:
                exp_penalty = -150
        elif req_type == "preferred":
            if years_req <= 2:
                exp_penalty = 0
            elif years_req == 3:
                exp_penalty = -20
            elif years_req >= 4:
                exp_penalty = -50
        elif req_type == "academic":
            exp_penalty = 0

        pre_ai_rank += exp_penalty
        job.score_breakdown["exp_penalty"] = exp_penalty

        # ── 2.5. PhD Penalty ──
        phd_penalty = 0
        if re.search(r"\bphd\b|\bpostdoc\b|\bpost-doc\b", text):
            phd_penalty = -100
        pre_ai_rank += phd_penalty
        job.score_breakdown["phd_penalty"] = phd_penalty

        # ── 3. Explicit Early-Career Signals (Internship/Fresher Priority) ──
        early_career_bonus = 0
        
        # Internship / New Grad / Fresher (+40)
        if any(re.search(p, text) for p in [
            r"\bintern(ship)?\b", r"\bfresher\b", r"\bnew grad(uate)?\b", 
            r"\bgraduate engineer\b", r"\buniversity graduate\b", 
            r"\bcollege graduate\b", r"\bco-?op\b", r"\buniversity program\b", 
            r"\bcampus hire\b", r"\bearly career\b", r"\bentry-?level\b", 
            r"\bjunior\b", r"\b0-1 years\b"
        ]):
            early_career_bonus += 40
            
        pre_ai_rank += early_career_bonus
        job.score_breakdown["early_career_bonus"] = early_career_bonus

        # ── 4. Role Relevance (Title) ──
        title_bonus = 0
        
        # Tier A (+60): AI Engineer, ML Engineer, GenAI, LLM, Computer Vision, Data/AI Engineering, etc.
        target_tier_a = [
            r"\bai engineer(ing)?\b", r"\bml engineer(ing)?\b", r"\bmachine learning\b", 
            r"\bai/ml\b", r"\bgenai\b", r"\bgenerative ai\b", r"\bllm\b", 
            r"\bcomputer vision\b", r"\bnlp\b", r"\bapplied ai\b", 
            r"\bapplied ml\b", r"\bai research\b", r"\bml research\b", r"\bdata engineering\b",
            r"\bdata scientist\b", r"\bai developer\b", r"\bml developer\b"
        ]
        
        # Tier B (+40): Software Engineer, Backend, Python, Full Stack.
        target_tier_b = [
            r"\bsoftware engineer(ing)?\b", r"\bsoftware developer\b", r"\bsoftware development\b", r"\bbackend\b", 
            r"\bpython\b", r"\bfull stack\b", r"\bfrontend\b", r"\bweb developer\b",
            r"\bplatform engineer\b", r"\binfrastructure\b", r"\bsre\b", r"\bdevops\b", r"\bapp developer\b"
        ]
        
        # Tier C (+20): ECE, Embedded, Electronics, Firmware, Robotics, Edge AI, IoT, FPGA, VLSI, etc.
        target_tier_c = [
            r"\bembedded\b", r"\belectronics\b", r"\bfirmware\b", r"\brobotics\b", 
            r"\bedge ai\b", r"\biot\b", r"\bfpga\b", r"\bvlsi\b", r"\bhardware\b", r"\bece\b"
        ]
        
        if any(re.search(p, title_lower) for p in target_tier_a):
            title_bonus = max(title_bonus, 60)
        elif any(re.search(p, title_lower) for p in target_tier_b):
            title_bonus = max(title_bonus, 40)
        elif any(re.search(p, title_lower) for p in target_tier_c):
            title_bonus = max(title_bonus, 20)
        elif re.search(r"\bdeveloper\b|\bengineer\b", title_lower):
            title_bonus = max(title_bonus, 10)
            
        pre_ai_rank += title_bonus
        job.score_breakdown["title_bonus"] = title_bonus
        
        # ── 5. Description Relevance (Keywords) ──
        # Max +10 each to avoid AI mention spam overpowering title
        ai_keywords = keywords["matching"]["positive"]["ai"]
        ai_hit_count = sum(1 for w in ai_keywords if re.search(rf"\b{re.escape(w)}\b", desc_lower))
        ai_bonus = min(ai_hit_count * 2, 10) 
        
        dev_keywords = keywords["matching"]["positive"]["development"]
        dev_hit_count = sum(1 for w in dev_keywords if re.search(rf"\b{re.escape(w)}\b", desc_lower))
        dev_bonus = min(dev_hit_count * 2, 10) 
        
        hw_keywords = keywords["matching"]["positive"]["hardware_ece"]
        hw_hit_count = sum(1 for w in hw_keywords if re.search(rf"\b{re.escape(w)}\b", desc_lower))
        hw_bonus = min(hw_hit_count * 2, 10)
        
        pre_ai_rank += ai_bonus + dev_bonus + hw_bonus
        job.score_breakdown["ai_bonus"] = ai_bonus
        job.score_breakdown["dev_bonus"] = dev_bonus
        job.score_breakdown["hw_bonus"] = hw_bonus

        # ── 6. India / Remote Alignment ──
        location_bonus = 0
        loc_lower = (job.location or "").lower()
        if re.search(r"\bindia\b", text):
            location_bonus += 15
        elif re.search(r"\bremote\b", text):
            location_bonus += 10
        elif re.search(r"\bbengaluru\b|\bbangalore\b|\bhyderabad\b|\bmumbai\b|\bpune\b|\bnoida\b|\bgurgaon\b|\bchennai\b|\bkolkata\b|\bdelhi\b", text):
            location_bonus += 15
        
        pre_ai_rank += location_bonus
        job.score_breakdown["location_bonus"] = location_bonus

        # ── 6.5. Foreign Location Penalty ──
        foreign_penalty = 0
        if loc_lower:
            is_india_or_remote = bool(re.search(r"\bindia\b|\bbengaluru\b|\bbangalore\b|\bhyderabad\b|\bmumbai\b|\bpune\b|\bnoida\b|\bgurgaon\b|\bchennai\b|\bkolkata\b|\bdelhi\b|\bremote\b", loc_lower))
            if not is_india_or_remote:
                foreign_keywords = [
                    "united states", "us", "usa", "uk", "united kingdom", "london", "australia", "sydney", 
                    "canada", "toronto", "vancouver", "germany", "berlin", "japan", "tokyo", "singapore",
                    "europe", "dublin", "ireland", "paris", "france", "san francisco", "new york", "california", "seattle", "washington", "boston", "austin"
                ]
                # Match \bus\b safely to avoid matching "plus" etc.
                if any(re.search(rf"\b{re.escape(f)}\b", loc_lower) for f in foreign_keywords):
                    foreign_penalty = -100
        pre_ai_rank += foreign_penalty
        job.score_breakdown["foreign_penalty"] = foreign_penalty

        # ── 7. Company Tier Tie-Breaker ──
        tier_bonus = 0
        for t1 in tiers.get("tier1", []):
            if normalize_company_name(t1) == company_slug:
                tier_bonus += 5
                break
        else:
            for t2 in tiers.get("tier2", []):
                if normalize_company_name(t2) == company_slug:
                    tier_bonus += 3
                    break
        
        startup_bonus = 5 if job.is_startup else 0
        pre_ai_rank += tier_bonus + startup_bonus
        job.score_breakdown["tier_bonus"] = tier_bonus
        job.score_breakdown["startup_bonus"] = startup_bonus

        # ── 8. Salary/stipend mention ──
        if re.search(r"\bstipend\b|\bfellowship\b|\bsalary\b", text):
            pre_ai_rank += 5

        job.pre_ai_rank = pre_ai_rank
        
        # ── 9. Pre-AI Classification (Location & Category) ──
        loc_type, work_mode, india_eligible = self.classify_location(job.location, text)
        job.location_type = loc_type
        job.work_mode = work_mode
        job.india_eligible = india_eligible
        job.job_category = self.classify_category(title_lower, desc_lower, getattr(job, 'is_startup', False))
        
        # ── 10. PPO & Company Signals (Career Priority) ──
        job.company_signal = self.classify_company_signal(company_slug, getattr(job, 'is_startup', False), tiers, text)
        job.ppo_signal, job.ppo_evidence = self.classify_ppo_signal(text)
        job.noc_confidence = self.classify_noc(job.company_signal, text)
        job.internship_duration = self.classify_duration(text)
        job.timeline_fit = self.classify_timeline_fit(text)
        job.stipend_tier = self.classify_stipend(getattr(job, 'salary', ""), desc_lower)
        
        company_bonus = 0
        if job.company_signal == "Established":
            company_bonus = 20
        elif job.company_signal == "Recognized Startup":
            company_bonus = 10
            
        noc_bonus = 0
        if job.noc_confidence == "High":
            noc_bonus = 15
        elif job.noc_confidence == "Medium":
            noc_bonus = 5

        duration_bonus = 0
        if job.internship_duration == "Strong (3-6 months)":
            duration_bonus = 20
        elif job.internship_duration == "Long (6+ months)":
            duration_bonus = 15
        elif job.internship_duration == "Standard (2-3 months)":
            duration_bonus = 10

        timeline_bonus = 0
        if job.timeline_fit == "High":
            timeline_bonus = 20
        elif job.timeline_fit == "Medium":
            timeline_bonus = 10

        stipend_bonus = 0
        if job.stipend_tier == "Both Semesters (₹30k+)":
            stipend_bonus = 20
        elif job.stipend_tier == "One Semester (₹10k-29k)":
            stipend_bonus = 10
            
        ppo_bonus = 0
        if job.ppo_signal == "Explicit PPO":
            ppo_bonus = 40
        elif job.ppo_signal == "Possible":
            ppo_bonus = 20
            
        job.career_priority = job.pre_ai_rank + company_bonus + ppo_bonus + noc_bonus + duration_bonus + timeline_bonus + stipend_bonus
        
        return job
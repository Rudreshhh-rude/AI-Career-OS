from app.config.manager import config
from app.utils.text import normalize_company_name
import re

keywords = config.load("keywords.yaml")
profile = config.load("profile.yaml")

from app.ranking.eligibility import is_job_closed, is_explicitly_non_india

class JobMatcher:

    def __init__(self):

        self.roles = [
            r.lower()
            for r in profile["candidate"]["target_roles"]
        ]

        self.blocked = keywords["matching"]["negative"]["senior"]

        self.intern_keywords = keywords["matching"]["positive"]["fresher"]

        # Blacklist
        self.blacklist = [
            b.lower() for b in profile.get("candidate", {}).get("blacklist", [])
        ]

    def keep(self, job):

        text = (
            job.title +
            " " +
            job.description
        ).lower()

        # Check explicit closure
        if is_job_closed(job.title, job.description, getattr(job, 'url_status', '')):
            return False

        # Check explicit non-India restriction (US-only, EU-only, UK-only, US work authorization)
        if is_explicitly_non_india(job.location, text):
            return False

        # Check blacklist
        company_slug = normalize_company_name(job.company)
        if any(normalize_company_name(b) == company_slug for b in self.blacklist):
            return False

        # Reject experienced positions based on title
        job_title_lower = job.title.lower()
        if any(re.search(rf"\b{re.escape(word)}\b", job_title_lower) for word in self.blocked):
            return False

        # Must have a tech or relevant signal — check title first
        # Broad tech signal list including ECE/hardware/research
        tech_keywords = [
            # Software
            "engineer", "developer", "programmer", "scientist", "backend",
            "ml", "ai", "machine learning", "frontend", "fullstack", "full-stack",
            "software", "infrastructure", "platform", "systems", "cloud",
            "security", "technical", "algorithms", "genai", "llm", "nlp",
            "computer vision", "data science", "data engineer",
            # Research
            "research", "researcher",
            # ECE/Hardware
            "embedded", "firmware", "hardware", "electronics", "fpga",
            "verilog", "systemverilog", "robotics", "iot", "vlsi", "dsp",
            "digital design", "semiconductor", "circuit", "microcontroller",
            "signal processing", "edge ai", "rtos",
            # General internship/grad signals
            "intern", "internship", "deep learning",
        ]
        has_tech_signal = False
        for word in tech_keywords:
            if re.search(rf"\b{re.escape(word)}\b", job_title_lower):
                has_tech_signal = True
                break

        if not has_tech_signal:
            return False

        score = 0

        # Role matching
        for role in self.roles:
            if re.search(rf"\b{re.escape(role)}\b", text):
                score += 2

        # Fresher signals
        for word in self.intern_keywords:
            if re.search(rf"\b{re.escape(word)}\b", text):
                score += 3

        # AI/ML signals
        ai_words = keywords["matching"]["positive"]["ai"]
        for word in ai_words:
            if re.search(rf"\b{re.escape(word)}\b", text):
                score += 1

        # Development signals
        dev_words = keywords["matching"]["positive"]["development"]
        for word in dev_words:
            if re.search(rf"\b{re.escape(word)}\b", text):
                score += 1

        # Hardware/ECE signals
        hw_words = keywords["matching"]["positive"]["hardware_ece"]
        for word in hw_words:
            if re.search(rf"\b{re.escape(word)}\b", text):
                score += 1

        # Research signals
        research_words = keywords["matching"]["positive"]["research"]
        for word in research_words:
            if re.search(rf"\b{re.escape(word)}\b", text):
                score += 1

        settings_data = config.load("settings.yaml") or {}
        min_score = settings_data.get("thresholds", {}).get("rule_matcher_min_score", 2)
        return score >= min_score
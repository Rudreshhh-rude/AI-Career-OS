import re

from app.config.manager import config

profile = config.load("profile.yaml")

# Flatten the skills list from the yaml
SKILLS = []
for category in profile["candidate"]["skills"].values():
    for skill in category:
        SKILLS.append(skill.lower())


FRESHER_PATTERNS = [
    r"freshers?",
    r"0\s*[-–]\s*1\s*years?",
    r"0\s*years?",
    r"entry[- ]level",
    r"graduate",
    r"intern",
    r"new grad",
]

NOT_FRESHER_PATTERNS = [
    r"2\+\s*years?",
    r"3\+\s*years?",
    r"5\+\s*years?",
    r"senior",
    r"staff",
    r"principal",
    r"lead",
    r"manager",
]


def extract_skills(text: str):
    text = text.lower()
    return sorted(
        {skill for skill in SKILLS if skill in text}
    )


def is_fresher_friendly(text: str):
    text = text.lower()

    if any(re.search(p, text) for p in NOT_FRESHER_PATTERNS):
        return False

    return any(re.search(p, text) for p in FRESHER_PATTERNS)
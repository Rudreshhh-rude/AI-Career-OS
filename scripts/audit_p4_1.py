import os
import sys

# Ensure project root is in PYTHONPATH
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8')

from app.utils.db_handler import get_connection
from app.models import Job
from app.ranking.scorer import JobScorer
import json
import re

def is_fresher_friendly(title, emp_type, exp):
    if not title: return False
    title = title.lower()
    emp_type = (emp_type or "").lower()
    exp = (exp or "").lower()
    terms = ["intern", "student", "graduate", "fresher", "junior", "associate", "new grad", "university", "early career", "0-1", "0-2"]
    return any(term in title or term in emp_type or term in exp for term in terms)

def main():
    print("Loading jobs from DB...")
    jobs = []
    # The DB schema has fresher_friendly as a boolean, but it's optional.
    
    with get_connection() as conn:
        cursor = conn.execute("SELECT title, company, location, url, source, description, fresher_friendly FROM jobs")
        for row in cursor:
            title, company, location, url, source, description, fresher_friendly = row
            job = Job(
                title=title,
                company=company,
                location=location,
                url=url,
                source=source,
                description=description
            )
            # The DB schema has fresher_friendly as a boolean, but it's optional.
            job.fresher_friendly = bool(fresher_friendly)
            jobs.append(job)
            
    scorer = JobScorer()
    print(f"Scoring {len(jobs)} jobs...")
    
    scored_jobs = []
    for job in jobs:
        scored_jobs.append(scorer.score(job))
        
    scored_jobs.sort(key=lambda x: x.pre_ai_rank, reverse=True)
    top_50 = scored_jobs[:50]
    
    india_count = 0
    remote_count = 0
    intern_count = 0
    fresher_count = 0
    senior_count = 0
    phd_count = 0
    irrelevant_count = 0
    
    for job in top_50:
        loc = (job.location or "").lower()
        title = (job.title or "").lower()
        desc = (job.description or "").lower()
        text = title + " " + desc
        
        # India
        if "india" in loc or "bangalore" in loc or "bengaluru" in loc or "pune" in loc or "mumbai" in loc or "hyderabad" in loc or "noida" in loc or "gurgaon" in loc:
            india_count += 1
            
        # Remote
        if "remote" in loc or "remote" in title:
            remote_count += 1
            
        # Internships
        if "intern" in title:
            intern_count += 1
            
        # Fresher/0-2
        years_req, req_type, _ = scorer.detect_experience(text)
        is_fresh = is_fresher_friendly(title, "", "") or job.fresher_friendly or (req_type in ["required", "preferred"] and years_req <= 2) or req_type == "academic"
        if is_fresh:
            fresher_count += 1
            
        # Senior/3+
        if req_type == "required" and years_req >= 3:
            senior_count += 1
        elif any(s in title.split() for s in ["senior", "sr", "sr.", "lead", "staff", "principal", "manager", "head"]):
            senior_count += 1
            
        # PhD
        if re.search(r"\bphd\b|\bpostdoc\b", text):
            phd_count += 1
            
        # Irrelevant (non-tech, sales, etc.)
        if any(s in title for s in ["sales", "recruiter", "marketing", "hr", "finance", "legal"]):
            irrelevant_count += 1

    print("\n--- P4.1 FINAL AUDIT ---")
    print(f"Total India jobs in Top 50: {india_count}")
    print(f"Total Remote jobs in Top 50: {remote_count}")
    print(f"Total Internships in Top 50: {intern_count}")
    print(f"Total Fresher/0-2 YOE in Top 50: {fresher_count}")
    print(f"Total Senior/3+ YOE in Top 50: {senior_count}")
    print(f"Total PhD-required in Top 50: {phd_count}")
    print(f"Total clearly irrelevant in Top 50: {irrelevant_count}")
    
    print("\nTOP 50 AFTER P4.1")
    print(f"{'Rank':<4} | {'Score':<6} | {'Company':<15} | {'Title':<45} | {'Location':<25}")
    print("-" * 105)
    for i, job in enumerate(top_50, 1):
        # truncate strings
        c = (job.company or "")[:15]
        t = (job.title or "")[:45]
        l = (job.location or "")[:25]
        print(f"{i:<4} | {job.pre_ai_rank:<6} | {c:<15} | {t:<45} | {l:<25}")

if __name__ == "__main__":
    main()

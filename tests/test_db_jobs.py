import sys
import os
import sqlite3
import re

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.models import Job
from app.ranking.scorer import JobScorer

def test_db_jobs():
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data', 'jobs.db'))
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT title, company, description, url, location, source 
        FROM jobs 
        WHERE strftime('%Y-%m-%d', created_at) >= date('now', '-1 day')
    """)
    jobs_data = cursor.fetchall()
    conn.close()
    
    scorer = JobScorer()
    scored_jobs = []
    
    for row in jobs_data:
        title, company, description, url, location, source = row
        if not description: continue
        job = Job(title=title, company=company, description=description, url=url, location=location, source=source)
        scored = scorer.score(job)
        scored_jobs.append(scored)
        
    scored_jobs.sort(key=lambda x: x.pre_ai_rank, reverse=True)
    
    print("--- TOP 15 JOBS FROM DATABASE ---")
    for i, j in enumerate(scored_jobs[:15]):
        print(f"Rank {j.pre_ai_rank}: {j.title} at {j.company}")
        
    print("\n--- CHECKING SPECIFIC INTERNSHIPS ---")
    internship_keywords = ["intern", "new grad", "2028", "early career"]
    for j in scored_jobs:
        text = (j.title + " " + j.description).lower()
        if any(re.search(rf"\b{re.escape(kw)}\b", text) for kw in internship_keywords):
            print(f"Rank {j.pre_ai_rank}: {j.title} at {j.company}")
            
if __name__ == "__main__":
    test_db_jobs()

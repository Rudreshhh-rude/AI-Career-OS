import sys
import os
import sqlite3
import re

def inspect_jobs():
    db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data', 'jobs.db'))
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT title, company, description
        FROM jobs 
        WHERE strftime('%Y-%m-%d', created_at) >= date('now', '-1 day')
    """)
    jobs = cursor.fetchall()
    conn.close()
    
    print(f"Total jobs in DB from today: {len(jobs)}")
    
    internship_keywords = ["intern", "internship", "new grad", "new graduate", "2028", "early career", "student", "entry level", "fresher"]
    found_jobs = []
    
    for title, company, description in jobs:
        if not description: continue
        text = (title + " " + description).lower()
        for kw in internship_keywords:
            if re.search(rf"\b{re.escape(kw)}\b", text):
                found_jobs.append((title, company, kw))
                break
                
    print(f"Found {len(found_jobs)} jobs with internship/new-grad keywords.")
    for title, company, kw in found_jobs[:20]:
        print(f"- {title} at {company} (matched: {kw})")

if __name__ == "__main__":
    inspect_jobs()

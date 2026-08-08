import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.models import Job
from app.ranking.scorer import JobScorer

def simulate():
    scorer = JobScorer()
    
    jobs = [
        Job(title="ML/AI Intern", company="StartupX", url="http", location="Remote", source="YC", 
            description="We are looking for an ML/AI intern to join our summer 2028 program. Python required."),
        Job(title="Research Intern", company="StartupX", url="http", location="Remote", source="YC", 
            description="Join as a Research Intern. Must be enrolled in a degree program."),
        Job(title="Software Engineering Intern", company="StartupX", url="http", location="Remote", source="YC", 
            description="Software Engineering Intern role for students. Python required."),
        Job(title="New Grad SWE", company="StartupX", url="http", location="Remote", source="YC", 
            description="New grad software engineer. 0-1 years of experience."),
        Job(title="Early Career SWE", company="StartupX", url="http", location="Remote", source="YC", 
            description="Early career role for junior engineers. You will learn a lot."),
        Job(title="Software Engineer", company="StartupX", url="http", location="Remote", source="YC", 
            description="Software Engineer. 1+ years of experience required."),
        Job(title="Software Engineer", company="StartupX", url="http", location="Remote", source="YC", 
            description="Software Engineer. 3+ years of experience required."),
        Job(title="Senior SWE", company="StartupX", url="http", location="Remote", source="YC", 
            description="Senior Software Engineer. Must have strong leadership skills."),
        Job(title="Sales Representative", company="StartupX", url="http", location="Remote", source="YC", 
            description="Entry level sales role. No coding required.")
    ]
    
    results = []
    for j in jobs:
        scored = scorer.score(j)
        results.append((scored.title, scored.pre_ai_rank))
        
    results.sort(key=lambda x: x[1], reverse=True)
    
    print("--- RANKING SIMULATION RESULTS ---")
    for r in results:
        print(f"Rank {r[1]}: {r[0]}")

if __name__ == "__main__":
    simulate()

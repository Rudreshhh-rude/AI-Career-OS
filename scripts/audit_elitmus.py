import asyncio
import aiohttp
from app.sources.elitmus import ELitmusSource
from app.utils.db_handler import init_db, get_connection, save_jobs
from app.ranking.scorer import JobScorer

async def audit():
    print("=== eLitmus Source Audit ===")
    
    # 1. Fetch
    source = ELitmusSource()
    print(f"Fetching from {source.name}...")
    
    async with aiohttp.ClientSession() as session:
        raw_jobs = await source.fetch_jobs(session)
        
    print(f"\nDiscovered {len(raw_jobs)} raw jobs from eLitmus.")
    if not raw_jobs:
        print("No jobs fetched. Audit aborted.")
        return
        
    # 2. Database Insertion and Deduplication
    init_db()
    conn = get_connection()
    
    pre_count = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    
    scorer = JobScorer()
    
    for i, job in enumerate(raw_jobs):
        # Pre-AI Scorer
        scorer.score(job)
        job.priority_score = job.pre_ai_rank
        if i < 3:
            print(f"Scored {job.title}: {job.priority_score}")
        
    try:
        save_jobs(raw_jobs)
    except Exception as e:
        print(f"DB Error: {e}")
                
    post_count = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    
    print("\n=== Database Stats ===")
    print(f"Total eLitmus Jobs in DB: {post_count - pre_count} (New Inserted)")
    
    # 3. Category Distribution (Newly fetched jobs)
    categories = {}
    for job in raw_jobs:
        cat = job.job_category
        categories[cat] = categories.get(cat, 0) + 1
        
    print("\n=== Category Distribution ===")
    for cat, count in sorted(categories.items(), key=lambda x: x[1], reverse=True):
        print(f"{cat}: {count}")
        
    # 4. Top 20 Ranked eLitmus Jobs
    print("\n=== Top 20 eLitmus Jobs by P4 Pre-AI Rank ===")
    # Fetch top 20 from DB explicitly for eLitmus
    rows = conn.execute(
        "SELECT title, company, url, priority_score, job_category "
        "FROM jobs WHERE source = 'eLitmus' "
        "ORDER BY priority_score DESC LIMIT 20"
    )
    for i, row in enumerate(rows, 1):
        print(f"{i:2d}. [Score: {row[3]:3d}] {row[0][:40]:40} | {row[1][:25]:25} | {row[4]}")
        print(f"    {row[2]}")
        
if __name__ == "__main__":
    asyncio.run(audit())

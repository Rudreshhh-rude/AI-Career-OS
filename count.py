import sqlite3
conn = sqlite3.connect('data/jobs.db')
print("Total pending:", conn.execute("SELECT count(*) FROM jobs WHERE ai_analysis_status='pending'").fetchone()[0])
print("India eligible:", conn.execute("SELECT count(*) FROM jobs WHERE ai_analysis_status='pending' AND india_eligible=1").fetchone()[0])
print("Foreign:", conn.execute("SELECT count(*) FROM jobs WHERE ai_analysis_status='pending' AND india_eligible=0").fetchone()[0])

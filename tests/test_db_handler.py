import pytest
import sqlite3
from unittest.mock import patch
from app.utils.db_handler import init_db, get_connection, save_jobs, get_new_jobs, remove_duplicates
from app.models import Job

@pytest.fixture
def memory_db():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    
    with patch("app.utils.db_handler.get_connection", return_value=conn):
        init_db()
        yield conn
    conn.close()

def test_init_db(memory_db):
    cursor = memory_db.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r[0] for r in cursor.fetchall()]
    assert "jobs" in tables
    assert "company_cache" in tables

def test_save_and_get_jobs(memory_db):
    job1 = Job(
        title="Software Engineer",
        company="OpenAI Inc.",
        location="Remote",
        url="https://example.com/1",
        description="Test desc",
        source="Test",
        ai_analysis_status="success"  # Non-pending = already processed, should NOT re-appear in new_jobs
    )
    
    save_jobs([job1])
    
    # Should not be new now (ai_analysis_status='success' → treated as already-processed)
    new_jobs = get_new_jobs([job1])
    assert len(new_jobs) == 0
    
    job2 = Job(
        title="Data Scientist",
        company="Anthropic",
        location="Remote",
        url="https://example.com/2",
        description="Test desc",
        source="Test"
    )
    
    new_jobs = get_new_jobs([job2])
    assert len(new_jobs) == 1
    assert new_jobs[0].title == "Data Scientist"


def test_remove_duplicates():
    job1 = Job(title="Engineer", company="Stripe", location="Remote", url="http://1", description="", source="")
    job2 = Job(title="Engineer", company="Stripe LLC", location="Remote", url="http://2", description="", source="")
    job3 = Job(title="Manager", company="Stripe", location="Remote", url="http://3", description="", source="")
    
    unique = remove_duplicates([job1, job2, job3])
    # job1 and job2 are dupes (same title and normalized company)
    assert len(unique) == 2

import pytest
import sqlite3
from app.utils.db_handler import (
    init_db, update_job_status, add_followup, get_followups,
    get_jobs_by_status, get_pipeline_stats, complete_followup, DB_FILE, get_connection
)
from datetime import datetime, timedelta

@pytest.fixture(autouse=True)
def test_db(monkeypatch, tmp_path):
    # Override DB_FILE to use a temporary file for tests
    test_db_file = tmp_path / "test_jobs.db"
    monkeypatch.setattr("app.utils.db_handler.DB_FILE", test_db_file)
    
    # Reset connection
    import app.utils.db_handler
    app.utils.db_handler._conn = None
    
    init_db()
    
    with get_connection() as conn:
        conn.execute("INSERT INTO jobs (title, company, status) VALUES ('Test SWE', 'TestCo', 'New')")
        conn.execute("INSERT INTO jobs (title, company, status) VALUES ('Test ML', 'AILab', 'New')")
        
    yield test_db_file

def test_update_job_status():
    success = update_job_status(1, "Applied")
    assert success is True
    
    jobs = get_jobs_by_status("Applied")
    assert len(jobs) == 1
    assert jobs[0]['title'] == 'Test SWE'

def test_followups():
    due_date = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")
    f_id = add_followup(1, "Check application portal", due_date)
    
    assert f_id > 0
    
    pending = get_followups(pending_only=True)
    assert len(pending) == 1
    assert pending[0]['notes'] == "Check application portal"
    
    complete_followup(f_id)
    
    pending = get_followups(pending_only=True)
    assert len(pending) == 0

def test_pipeline_stats():
    update_job_status(1, "Applied")
    update_job_status(2, "Rejected")
    
    stats = get_pipeline_stats()
    assert stats['total_jobs_in_db'] == 2
    assert stats['status_breakdown']['Applied'] == 1
    assert stats['status_breakdown']['Rejected'] == 1

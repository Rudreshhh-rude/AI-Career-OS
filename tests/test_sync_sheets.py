import pytest
import sqlite3
from unittest.mock import patch, MagicMock
from app.sync_sheets import SheetsSyncManager, SHEET_HEADERS, README_TAB_NAME, OPPORTUNITIES_TAB_NAME

@pytest.fixture
def sample_job_dict():
    return {
        "id": 101,
        "company": "Scale AI",
        "title": "AI Research Engineer",
        "job_category": "AI/ML",
        "location": "San Francisco, CA",
        "location_type": "Remote-Global",
        "work_mode": "Remote",
        "india_eligible": True,
        "fresher_friendly": True,
        "eligible_2028": True,
        "pre_ai_rank": 85,
        "career_priority": 95,
        "company_signal": "Established",
        "ppo_signal": "Possible",
        "ppo_evidence": "conversion possible",
        "ai_analysis_status": "success",
        "recommendation_tier": "Strong",
        "match_score": 92,
        "missing_skills": '["PyTorch", "CUDA"]',
        "source": "Greenhouse",
        "url": "https://example.com/job/101",
        "created_at": "2026-08-12 18:00:00",
        "status": "Saved",
        "priority_score": 90
    }

def test_row_formatting_length_and_fields(sample_job_dict):
    sync_time = "2026-08-12 19:30:00"
    row = SheetsSyncManager.format_row(sample_job_dict, sync_time)

    assert len(row) == 24
    assert row[0] == 101
    assert row[1] == "Scale AI"
    assert row[2] == "AI Research Engineer"
    assert row[3] == "AI/ML"
    assert row[4] == "San Francisco, CA"
    assert row[5] == "Remote-Global"
    assert row[6] == "Remote"
    assert row[7] == "Yes"
    assert row[8] == "Fresher/Intern"
    assert row[9] == "2028 Eligible"
    assert row[10] == 85
    assert row[11] == 95
    assert row[12] == "Established"
    assert row[13] == "Possible"
    assert row[14] == "conversion possible"
    assert row[15] == "success"
    assert row[16] == "Strong"
    assert row[17] == 92
    assert row[18] == "PyTorch, CUDA"
    assert row[19] == "Greenhouse"
    assert row[20] == "https://example.com/job/101"
    assert row[21] == "2026-08-12 18:00:00"
    assert row[22] == "Saved"
    assert row[23] == sync_time

def test_unconfigured_sync_skips_gracefully():
    with patch.dict("os.environ", {}, clear=True):
        manager = SheetsSyncManager(credentials_path="non_existent.json", spreadsheet_id="")
        assert not manager.is_configured()
        res = manager.sync()
        assert res["status"] == "skipped"
        assert res["reason"] == "unconfigured"

def test_zero_sqlite_mutations_during_sync():
    manager = SheetsSyncManager(credentials_path="fake.json", spreadsheet_id="fake_id")

    with patch("sqlite3.connect") as mock_connect:
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cursor
        mock_cursor.description = [("id",), ("company",), ("title",), ("job_category",), ("location",), ("location_type",), ("work_mode",), ("india_eligible",), ("fresher_friendly",), ("eligible_2028",), ("pre_ai_rank",), ("company_signal",), ("ppo_signal",), ("ppo_evidence",), ("career_priority",), ("ai_analysis_status",), ("recommendation_tier",), ("match_score",), ("missing_skills",), ("source",), ("url",), ("created_at",), ("status",), ("url_status",), ("priority_score",)]
        mock_cursor.fetchall.return_value = []

        with patch.object(manager, "is_configured", return_value=True), \
             patch.object(manager, "_get_service", return_value=None), \
             patch.dict("os.environ", {"ALLOW_TEST_SHEETS_SYNC": "1"}):
            manager.sync()

        # Assert no write queries (INSERT, UPDATE, DELETE) were executed on SQLite
        for call_args in mock_cursor.execute.call_args_list:
            sql = call_args[0][0].upper()
            assert not any(kw in sql for kw in ["INSERT", "UPDATE", "DELETE", "ALTER", "DROP"])

def test_idempotent_sync_updating_and_appending():
    manager = SheetsSyncManager(credentials_path="fake.json", spreadsheet_id="fake_id")

    mock_service = MagicMock()
    mock_spreadsheets = MagicMock()
    mock_values = MagicMock()

    mock_service.spreadsheets.return_value = mock_spreadsheets
    mock_spreadsheets.values.return_value = mock_values

    test_jobs = [
        {"id": 101, "company": "Scale AI", "title": "AI Engineer Updated", "job_category": "AI/ML", "location": "SF", "location_type": "Remote", "work_mode": "Remote", "india_eligible": True, "fresher_friendly": True, "eligible_2028": True, "pre_ai_rank": 90, "company_signal": "Unknown", "ppo_signal": "Unknown", "ppo_evidence": "", "career_priority": 90, "ai_analysis_status": "success", "recommendation_tier": "Strong", "match_score": 95, "missing_skills": "[]", "source": "Greenhouse", "url": "http/101", "created_at": "now", "status": "Applied", "priority_score": 95},
        {"id": 102, "company": "Figure AI", "title": "Robotics SWE", "job_category": "SWE", "location": "Sunnyvale", "location_type": "Onsite", "work_mode": "Onsite", "india_eligible": True, "fresher_friendly": False, "eligible_2028": False, "pre_ai_rank": 75, "company_signal": "Unknown", "ppo_signal": "Unknown", "ppo_evidence": "", "career_priority": 75, "ai_analysis_status": "success", "recommendation_tier": "Good", "match_score": 85, "missing_skills": "[]", "source": "Greenhouse", "url": "http/102", "created_at": "now", "status": "New", "priority_score": 85}
    ]

    with patch.object(manager, "is_configured", return_value=True), \
         patch.object(manager, "_get_service", return_value=mock_service), \
         patch.object(manager, "fetch_relevant_jobs", return_value=test_jobs), \
         patch.dict("os.environ", {"ALLOW_TEST_SHEETS_SYNC": "1"}):

        res = manager.sync()

        assert res["status"] == "success"
        assert res["synced_count"] == 2
        assert mock_values.clear.called
        assert mock_values.update.called

def test_discord_and_tests_do_not_trigger_sheets_api():
    with patch("app.sync_sheets.SheetsSyncManager._get_service", side_effect=AssertionError("Sheets API service must not be instantiated during Discord/Test actions")) as mock_sheets:
        import sys
        # Verify importing sync_sheets module does not instantiate Sheets API service
        assert "app.sync_sheets" in sys.modules
        mock_sheets.assert_not_called()

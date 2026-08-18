import os
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

from dotenv import load_dotenv
from app.utils.db_handler import get_connection
from app.utils.logger import logger

load_dotenv()
load_dotenv(Path("config/.env"))

# Headers for the main Opportunities sheet tab
SHEET_HEADERS = [
    "Job ID",
    "Company",
    "Title",
    "Category",
    "Location",
    "Location Type",
    "Work Mode",
    "India Eligible",
    "Job Type",
    "Experience Requirement",
    "Pre-AI Rank",
    "Career Priority",
    "Company Signal",
    "NOC Confidence",
    "Internship Duration",
    "Timeline Fit",
    "Stipend Tier",
    "PPO Signal",
    "PPO Evidence",
    "AI Status",
    "AI Tier",
    "AI Match Score",
    "Skill Gaps",
    "Source",
    "Application URL",
    "Discovered At",
    "Application Status",
    "Last Synced"
]

README_TAB_NAME = "README & Filter Guide"
OPPORTUNITIES_TAB_NAME = "Opportunities"

README_CONTENT = [
    ["AI Career OS - Google Sheets Dashboard & Filter Guide"],
    [""],
    ["Overview:"],
    ["This sheet automatically mirrors high-value opportunities from the local AI Career OS database (jobs.db)."],
    ["SQLite remains the single source of truth; this sheet is a presentation and filtering view."],
    [""],
    ["How to Filter & Sort:"],
    ["1. By Role Category (Category Column):"],
    ["   - Filter for 'AI/ML' to view Generative AI, Machine Learning, Data Science roles."],
    ["   - Filter for 'SWE' to view Software Engineering, Full-Stack, and Developer roles."],
    ["   - Filter for 'Research' to view AI Research and Lab positions."],
    ["   - Filter for 'Embedded/ECE' to view Microcontrollers, Hardware, and VLSI opportunities."],
    [""],
    ["2. By Experience & Eligibility:"],
    ["   - Experience Requirement: Filter for '2028 Eligible' or 'Fresher Friendly'."],
    ["   - India Eligible: Filter for 'Yes' to focus on roles open to India applicants."],
    ["   - Location Type / Work Mode: Filter for 'Remote-Global', 'Remote-India', or 'Onsite'."],
    [""],
    ["3. By AI Analysis & Recommendation:"],
    ["   - AI Tier: Filter for 'Strong', 'Good', 'Possible', or 'pending'."],
    ["   - Pending AI: Filter AI Status = 'pending' to review fresh opportunities before AI analysis."],
    [""],
    ["4. By Application Tracking:"],
    ["   - Application Status: Track roles as 'New', 'Saved', 'Applied', 'Interview', or 'Offer'."],
    [""],
    ["Note: This sheet is automatically updated at the end of every discovery run."]
]

class SheetsSyncManager:
    """
    Idempotent Google Sheets synchronization manager.
    Reads relevant opportunities from SQLite and mirrors them to Google Sheets.
    """

    def __init__(self, credentials_path: Optional[str] = None, spreadsheet_id: Optional[str] = None):
        self.spreadsheet_id = spreadsheet_id or os.environ.get("GOOGLE_SPREADSHEET_ID")
        self.credentials_path = credentials_path or os.environ.get("GOOGLE_SHEETS_CREDENTIALS_FILE") or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
        self.credentials_json = os.environ.get("GOOGLE_SHEETS_CREDENTIALS_JSON")

        # Try loading config settings if missing
        if not self.spreadsheet_id or (not self.credentials_path and not self.credentials_json):
            try:
                from app.config.manager import config
                settings = config.load("settings.yaml") or {}
                sheets_cfg = settings.get("sheets", {})
                if not self.spreadsheet_id:
                    self.spreadsheet_id = sheets_cfg.get("spreadsheet_id")
                if not self.credentials_path and not self.credentials_json:
                    self.credentials_path = sheets_cfg.get("credentials_file", "config/google_credentials.json")
            except Exception:
                pass

    def is_configured(self) -> bool:
        if not self.spreadsheet_id:
            return False
        if self.credentials_json:
            return True
        if self.credentials_path and Path(self.credentials_path).exists():
            return True
        return False

    def _get_service(self):
        if not self.is_configured():
            return None

        try:
            from google.oauth2.service_account import Credentials
            from googleapiclient.discovery import build

            scopes = ["https://www.googleapis.com/auth/spreadsheets"]

            if self.credentials_json:
                info = json.loads(self.credentials_json)
                creds = Credentials.from_service_account_info(info, scopes=scopes)
            else:
                creds = Credentials.from_service_account_file(self.credentials_path, scopes=scopes)

            service = build("sheets", "v4", credentials=creds)
            return service
        except Exception as e:
            logger.warning(f"[Google Sheets] Failed to initialize API service: {e}")
            return None

    def fetch_relevant_jobs(self) -> List[Dict[str, Any]]:
        """
        Fetch relevant jobs from SQLite (Read-Only).
        Includes:
        - Strong / Good / Possible recommendation tiers
        - Genuinely relevant pending jobs (pre_ai_rank >= 30 or priority_score >= 30)
        - Saved / Applied / Interview / Offer tracking statuses
        """
        query = """
            SELECT id, company, title, job_category, location, location_type, work_mode,
                   india_eligible, fresher_friendly, eligible_2028, pre_ai_rank,
                   company_signal, ppo_signal, ppo_evidence, noc_confidence, internship_duration,
                   timeline_fit, stipend_tier, career_priority,
                   ai_analysis_status, recommendation_tier, match_score, missing_skills,
                   source, url, created_at, status, url_status, priority_score
            FROM jobs
            WHERE (india_eligible = 1 OR india_eligible IS NULL)
            AND (
                recommendation_tier IN ('Strong', 'Good', 'Possible')
                OR (ai_analysis_status = 'pending' AND (pre_ai_rank >= 30 OR priority_score >= 30))
                OR status IN ('Saved', 'Applied', 'Interview', 'Offer')
            )
            AND (url_status IS NULL OR url_status NOT IN ('closed', 'expired', '404', 'dead'))
            AND (status IS NULL OR status NOT IN ('hidden', 'closed', 'expired'))
            ORDER BY career_priority DESC, priority_score DESC, created_at DESC
        """
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query)
            columns = [column[0] for column in cursor.description]
            rows = cursor.fetchall()
            return [dict(zip(columns, row)) for row in rows]

    @staticmethod
    def format_row(job: Dict[str, Any], sync_time: str) -> List[Any]:
        """Format a SQLite job dictionary into the 20-column Google Sheets row format."""
        job_id = job.get("id")
        company = job.get("company", "Unknown")
        title = job.get("title", "Unknown Role")
        category = job.get("job_category") or "Unknown"
        location = job.get("location") or "Unknown"
        loc_type = job.get("location_type") or "Unknown"
        work_mode = job.get("work_mode") or "Unknown"
        ie = job.get("india_eligible")
        if ie == 1 or ie is True:
            india_el = "Yes"
        elif ie == 0 or ie is False:
            india_el = "No"
        else:
            india_el = "Unknown"

        fresher = bool(job.get("fresher_friendly"))
        e2028 = bool(job.get("eligible_2028"))

        if fresher or e2028:
            job_type = "Fresher/Intern"
        else:
            job_type = "Experienced"

        if e2028:
            exp_req = "2028 Eligible"
        elif fresher:
            exp_req = "Fresher Friendly"
        else:
            exp_req = "Experienced"

        pre_ai_rank = job.get("pre_ai_rank") or 0
        career_priority = job.get("career_priority") or 0
        company_signal = job.get("company_signal") or "Unknown"
        noc_confidence = job.get("noc_confidence") or "Unknown"
        internship_duration = job.get("internship_duration") or "Unknown"
        timeline_fit = job.get("timeline_fit") or "Unknown"
        stipend_tier = job.get("stipend_tier") or "Unknown"
        ppo_signal = job.get("ppo_signal") or "Unknown"
        ppo_evidence = job.get("ppo_evidence") or ""
        
        ai_status = job.get("ai_analysis_status") or "pending"
        ai_tier = job.get("recommendation_tier") or "Unknown"
        match_score = job.get("match_score") or 0

        skills_raw = job.get("missing_skills")
        if isinstance(skills_raw, str):
            try:
                skills_list = json.loads(skills_raw)
            except Exception:
                skills_list = []
        elif isinstance(skills_raw, list):
            skills_list = skills_raw
        else:
            skills_list = []

        skill_gaps_str = ", ".join(skills_list) if skills_list else ""

        source = job.get("source") or ""
        url = job.get("url") or ""
        created_at = job.get("created_at") or ""
        app_status = job.get("status") or "New"

        return [
            job_id,
            company,
            title,
            category,
            location,
            loc_type,
            work_mode,
            india_el,
            job_type,
            exp_req,
            pre_ai_rank,
            career_priority,
            company_signal,
            noc_confidence,
            internship_duration,
            timeline_fit,
            stipend_tier,
            ppo_signal,
            ppo_evidence,
            ai_status,
            ai_tier,
            match_score,
            skill_gaps_str,
            source,
            url,
            created_at,
            app_status,
            sync_time
        ]

    def sync(self) -> Dict[str, Any]:
        """
        Perform an idempotent sync from SQLite to Google Sheets.
        Returns sync stats dictionary.
        """
        if os.environ.get("PYTEST_CURRENT_TEST") and not os.environ.get("ALLOW_TEST_SHEETS_SYNC"):
            logger.info("[Google Sheets] Test runner detected. Skipping live sync.")
            return {"status": "skipped", "reason": "test_runner_active"}

        if not self.is_configured():
            logger.info("[Google Sheets] Integration not configured (missing credentials or spreadsheet ID). Skipping sync.")
            return {"status": "skipped", "reason": "unconfigured"}

        service = self._get_service()
        if not service:
            logger.warning("[Google Sheets] Could not establish service connection. Skipping sync.")
            return {"status": "skipped", "reason": "connection_failed"}

        try:
            sync_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            jobs = self.fetch_relevant_jobs()

            sheets_api = service.spreadsheets()

            # Ensure README tab exists
            try:
                sheets_api.values().get(
                    spreadsheetId=self.spreadsheet_id,
                    range=f"'{README_TAB_NAME}'!A1"
                ).execute()
            except Exception:
                # Create README tab
                try:
                    sheets_api.batchUpdate(
                        spreadsheetId=self.spreadsheet_id,
                        body={"requests": [{"addSheet": {"properties": {"title": README_TAB_NAME}}}]}
                    ).execute()
                    sheets_api.values().update(
                        spreadsheetId=self.spreadsheet_id,
                        range=f"'{README_TAB_NAME}'!A1",
                        valueInputOption="RAW",
                        body={"values": README_CONTENT}
                    ).execute()
                except Exception as e:
                    logger.warning(f"[Google Sheets] Could not setup README tab: {e}")

            # Ensure Opportunities tab exists
            try:
                existing_res = sheets_api.values().get(
                    spreadsheetId=self.spreadsheet_id,
                    range=f"'{OPPORTUNITIES_TAB_NAME}'!A:AB"
                ).execute()
                existing_values = existing_res.get("values", [])
            except Exception:
                # Tab might not exist or be named Sheet1
                try:
                    sheets_api.batchUpdate(
                        spreadsheetId=self.spreadsheet_id,
                        body={"requests": [{"addSheet": {"properties": {"title": OPPORTUNITIES_TAB_NAME}}}]}
                    ).execute()
                except Exception:
                    pass
                existing_values = []

            # Format all jobs in sorted order (career_priority DESC), limited to Top 30
            all_rows = [SHEET_HEADERS]
            for job in jobs[:30]:
                all_rows.append(self.format_row(job, sync_time))

            # Clear existing content and update with sorted India-eligible jobs
            try:
                sheets_api.values().clear(
                    spreadsheetId=self.spreadsheet_id,
                    range=f"'{OPPORTUNITIES_TAB_NAME}'!A:AB"
                ).execute()
            except Exception:
                pass

            sheets_api.values().update(
                spreadsheetId=self.spreadsheet_id,
                range=f"'{OPPORTUNITIES_TAB_NAME}'!A1:AB{len(all_rows)}",
                valueInputOption="USER_ENTERED",
                body={"values": all_rows}
            ).execute()

            logger.info(f"[Google Sheets] Sync successful: {len(jobs)} India-eligible opportunities written (sorted by highest Pre-AI score).")
            return {
                "status": "success",
                "synced_count": len(jobs),
                "updated_count": 0,
                "appended_count": len(jobs)
            }

        except Exception as e:
            logger.warning(f"[Google Sheets] Idempotent sync failed: {e}")
            return {"status": "failed", "error": str(e)}


async def sync_sheets_from_pipeline():
    """Asynchronous post-pipeline helper to run Google Sheets sync safely."""
    manager = SheetsSyncManager()
    if manager.is_configured():
        logger.info("[Google Sheets] Triggering post-discovery pipeline sync...")
        return manager.sync()
    else:
        logger.info("[Google Sheets] Integration not configured. Skipping post-pipeline sync.")
        return {"status": "skipped", "reason": "unconfigured"}


if __name__ == "__main__":
    manager = SheetsSyncManager()
    res = manager.sync()
    print(f"Google Sheets Sync Output: {res}")

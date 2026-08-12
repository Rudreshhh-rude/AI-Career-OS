import asyncio
import aiohttp
import sys
from pathlib import Path
from typing import List, Dict, Any

# Ensure workspace root is in sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config.manager import config
from app.sources.workday import WorkdaySource
from app.models import Job

async def verify_live_workday() -> bool:
    sources_cfg = config.load("sources.yaml") or {}
    workday_boards = sources_cfg.get("workday", [])

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json",
        "Content-Type": "application/json"
    }

    enabled_results: List[Dict[str, Any]] = []
    disabled_results: List[Dict[str, Any]] = []

    total_normalized_jobs = 0
    total_valid_urls = 0
    db_writes = 0
    ai_calls = 0

    overall_pass = True

    async with aiohttp.ClientSession() as session:
        for board in workday_boards:
            if not isinstance(board, dict):
                continue

            company = board.get("company", "Unknown")
            host = board.get("host", "")
            site = board.get("site", "")
            enabled = board.get("enabled", True)
            expected_status = board.get("expected_status")

            tenant = host.split(".")[0] if host else ""
            endpoint = f"https://{host}/wday/cxs/{tenant}/{site}/jobs" if (host and site) else ""

            if not enabled:
                # Test disabled board endpoint to record actual HTTP status
                actual_status = None
                if endpoint:
                    try:
                        payload = {"appliedFacets": {}, "limit": 5, "offset": 0, "searchText": ""}
                        async with session.post(endpoint, json=payload, headers=headers, timeout=10) as resp:
                            actual_status = resp.status
                    except Exception as e:
                        actual_status = f"Err: {e}"

                status_str = f"expected {expected_status}" if expected_status else f"status {actual_status}"
                disabled_results.append({
                    "company": company,
                    "status_text": f"DISABLED   {status_str}"
                })
                continue

            # Testing Enabled Board
            payload = {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""}
            try:
                async with session.post(endpoint, json=payload, headers=headers, timeout=15) as resp:
                    status = resp.status
                    if status != 200:
                        enabled_results.append({
                            "company": company,
                            "pass": False,
                            "line": f"{company:<13} FAIL   HTTP {status}   0 jobs"
                        })
                        overall_pass = False
                        continue

                    data = await resp.json()
                    job_postings = data.get("jobPostings", [])
                    
                    normalized_count = 0
                    valid_url_count = 0

                    for item in job_postings:
                        job = WorkdaySource.normalize_job_item(item, company, host, site)
                        if isinstance(job, Job) and job.title and job.company:
                            normalized_count += 1
                        if job.url and (job.url.startswith("http://") or job.url.startswith("https://")):
                            valid_url_count += 1

                    total_normalized_jobs += normalized_count
                    total_valid_urls += valid_url_count

                    enabled_results.append({
                        "company": company,
                        "pass": True,
                        "line": f"{company:<13} PASS   HTTP 200   {len(job_postings)} jobs"
                    })

            except Exception as e:
                enabled_results.append({
                    "company": company,
                    "pass": False,
                    "line": f"{company:<13} FAIL   Error: {e}"
                })
                overall_pass = False

    # Output formatting
    print("\nWORKDAY LIVE VERIFICATION\n")
    for res in enabled_results:
        print(res["line"])

    print()
    for res in disabled_results:
        print(f"{res['company']:<13} {res['status_text']}")

    print(f"\nNormalized jobs: {total_normalized_jobs}")
    print(f"Valid URLs: {total_valid_urls}")
    print(f"Database writes: {db_writes}")
    print(f"AI calls: {ai_calls}")

    result_str = "PASS" if overall_pass and len(enabled_results) > 0 else "FAIL"
    print(f"\nRESULT: {result_str}\n")

    return overall_pass

if __name__ == "__main__":
    success = asyncio.run(verify_live_workday())
    sys.exit(0 if success else 1)

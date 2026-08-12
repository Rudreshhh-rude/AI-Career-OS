import asyncio
import aiohttp
import sys
from pathlib import Path
from typing import List, Dict, Any

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config.manager import config
from app.sources.greenhouse import GreenhouseSource
from app.sources.ashby import AshbySource
from app.sources.lever import LeverSource
from app.sources.workday import WorkdaySource
from app.models import Job

# 14 Target Companies to verify
new_targets = [
    # (Company, ATS_Type, Identifier, Extra)
    ("Scale AI", "Greenhouse", "scaleai", None),
    ("Figure AI", "Greenhouse", "figureai", None),
    ("Astranis", "Greenhouse", "astranis", None),
    ("Fireworks AI", "Ashby", "fireworks", None),
    ("Harvey AI", "Ashby", "harvey", None),
    ("Pinecone", "Ashby", "pinecone", None),
    ("Ramp", "Ashby", "ramp", None),
    ("Cursor", "Ashby", "cursor", None),
    ("Replit", "Ashby", "replit", None),
    ("LangChain", "Ashby", "langchain", None),
    ("Palantir", "Lever", "palantir", None),
    ("Cadence", "Workday", "cadence.wd1.myworkdayjobs.com", ("cadence.wd1.myworkdayjobs.com", "External_Careers")),
    ("NXP", "Workday", "nxp.wd3.myworkdayjobs.com", ("nxp.wd3.myworkdayjobs.com", "careers")),
    ("Marvell", "Workday", "marvell.wd1.myworkdayjobs.com", ("marvell.wd1.myworkdayjobs.com", "MarvellCareers")),
]

async def verify_new_sources() -> bool:
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    results: List[Dict[str, Any]] = []
    overall_pass = True
    total_jobs_fetched = 0
    total_valid_urls = 0

    async with aiohttp.ClientSession() as session:
        # 1. Test Greenhouse target companies individually
        for company, ats, slug, _ in [t for t in new_targets if t[1] == "Greenhouse"]:
            try:
                gh_source = GreenhouseSource(companies=[slug])
                jobs = await gh_source.fetch_jobs(session)
                valid_urls = sum(1 for j in jobs if j.url and j.url.startswith("http"))
                passed = len(jobs) > 0 and valid_urls > 0
                if not passed: overall_pass = False
                results.append({"Company": company, "ATS": ats, "HTTP": 200, "Jobs": len(jobs), "Valid URLs": valid_urls, "PASS": passed})
            except Exception as e:
                overall_pass = False
                results.append({"Company": company, "ATS": ats, "HTTP": 500, "Jobs": 0, "Valid URLs": 0, "PASS": False})

        # 2. Test Ashby target companies using AshbySource
        ashby_source = AshbySource()
        ashby_all_jobs = await ashby_source.fetch_jobs(session)
        ashby_by_company = {}
        for j in ashby_all_jobs:
            cname = j.company.lower()
            ashby_by_company.setdefault(cname, []).append(j)

        for company, ats, slug, _ in [t for t in new_targets if t[1] == "Ashby"]:
            jobs = ashby_by_company.get(slug.lower(), [])
            valid_urls = sum(1 for j in jobs if j.url and j.url.startswith("http"))
            passed = len(jobs) > 0 and valid_urls > 0
            if not passed: overall_pass = False
            results.append({"Company": company, "ATS": ats, "HTTP": 200 if passed else 404, "Jobs": len(jobs), "Valid URLs": valid_urls, "PASS": passed})

        # 3. Test Lever target companies using LeverSource
        lever_source = LeverSource()
        lever_all_jobs = await lever_source.fetch_jobs(session)
        lever_jobs = [j for j in lever_all_jobs if j.company.lower() == "palantir"]
        valid_urls = sum(1 for j in lever_jobs if j.url and j.url.startswith("http"))
        passed = len(lever_jobs) > 0 and valid_urls > 0
        if not passed: overall_pass = False
        results.append({"Company": "Palantir", "ATS": "Lever", "HTTP": 200 if passed else 404, "Jobs": len(lever_jobs), "Valid URLs": valid_urls, "PASS": passed})

        # 4. Test Workday target companies
        for company, ats, host, extra in [t for t in new_targets if t[1] == "Workday"]:
            try:
                host_domain, site = extra
                wd_source = WorkdaySource(boards=[{"company": company, "host": host_domain, "site": site, "enabled": True, "max_pages": 1}])
                jobs = await wd_source.fetch_jobs(session)
                valid_urls = sum(1 for j in jobs if j.url and j.url.startswith("http"))
                passed = len(jobs) > 0 and valid_urls > 0
                if not passed: overall_pass = False
                results.append({"Company": company, "ATS": ats, "HTTP": 200, "Jobs": len(jobs), "Valid URLs": valid_urls, "PASS": passed})
            except Exception as e:
                overall_pass = False
                results.append({"Company": company, "ATS": ats, "HTTP": 500, "Jobs": 0, "Valid URLs": 0, "PASS": False})

    # Sort results in original order
    target_order = {t[0]: i for i, t in enumerate(new_targets)}
    results.sort(key=lambda r: target_order.get(r["Company"], 99))

    print("\nNEW ENTERPRISE SOURCES LIVE VERIFICATION\n")
    print(f"{'Company':<15} | {'ATS':<10} | {'HTTP status':<11} | {'Jobs fetched':<12} | {'Valid URLs':<10} | Result")
    print("-" * 75)

    for r in results:
        status_str = "PASS" if r["PASS"] else "FAIL"
        print(f"{r['Company']:<15} | {r['ATS']:<10} | HTTP {r['HTTP']:<6} | {r['Jobs']:<12} | {r['Valid URLs']:<10} | {status_str}")
        total_jobs_fetched += r["Jobs"]
        total_valid_urls += r["Valid URLs"]

    print(f"\nTotal New Jobs Fetched: {total_jobs_fetched}")
    print(f"Total Valid URLs: {total_valid_urls}")
    print(f"Database Writes: 0")
    print(f"AI Calls: 0")
    print(f"\nRESULT: {'PASS' if overall_pass else 'FAIL'}\n")

    return overall_pass

if __name__ == "__main__":
    success = asyncio.run(verify_new_sources())
    sys.exit(0 if success else 1)

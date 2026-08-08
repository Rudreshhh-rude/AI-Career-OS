import pandas as pd
from pathlib import Path

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

CSV_FILE = DATA_DIR / "jobs.csv"


def remove_duplicates(jobs):
    seen = set()
    unique_jobs = []

    for job in jobs:
        key = (
            job.title.strip().lower(),
            job.company.strip().lower(),
        )

        if key not in seen:
            seen.add(key)
            unique_jobs.append(job)

    return unique_jobs


def get_existing_keys():
    if not CSV_FILE.exists():
        return set()

    df = pd.read_csv(CSV_FILE)

    return set(
        zip(
            df["title"].str.lower(),
            df["company"].str.lower(),
        )
    )


def get_new_jobs(jobs):
    existing = get_existing_keys()

    new_jobs = []

    for job in jobs:
        key = (
            job.title.strip().lower(),
            job.company.strip().lower(),
        )

        if key not in existing:
            new_jobs.append(job)

    return new_jobs


def save_jobs(jobs):

    rows = []

    for job in jobs:
        rows.append({
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "source": job.source,
            "url": job.url,
            "experience": job.experience,
            "salary": job.salary,
            "employment_type": job.employment_type,
            "skills": ", ".join(job.skills),
            "fresher": job.fresher_friendly,
            "eligible_2028": job.eligible_2028,
        })

    new_df = pd.DataFrame(rows)

    if CSV_FILE.exists():
        old_df = pd.read_csv(CSV_FILE)
        final_df = pd.concat([old_df, new_df], ignore_index=True)
    else:
        final_df = new_df

    final_df.to_csv(CSV_FILE, index=False)
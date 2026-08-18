import sqlite3
import json
from pathlib import Path

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

DB_FILE = DATA_DIR / "jobs.db"

_conn = None

def get_connection():
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(DB_FILE, check_same_thread=False)
        _conn.execute("PRAGMA journal_mode=WAL;")
        _conn.execute("PRAGMA synchronous=NORMAL;")
    return _conn


def init_db():
    query = """
    CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        company TEXT,
        location TEXT,
        url TEXT UNIQUE,
        source TEXT,
        
        description TEXT,
        
        quality_score INTEGER,
        match_score INTEGER,
        priority_score INTEGER,
        
        eligible_2028 BOOLEAN,
        fresher_friendly BOOLEAN,
        should_apply BOOLEAN,
        
        required_skills TEXT,
        preferred_skills TEXT,
        missing_skills TEXT,
        
        ai_reason TEXT,
        ai_provider TEXT,
        ai_analysis_status TEXT DEFAULT 'pending',
        
        status TEXT DEFAULT 'New',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """
    cache_query = """
    CREATE TABLE IF NOT EXISTS company_cache (
        company_name TEXT PRIMARY KEY,
        industry TEXT,
        products TEXT,
        size TEXT,
        remote_policy TEXT,
        summary TEXT,
        last_updated DATETIME DEFAULT CURRENT_TIMESTAMP,
        pre_ai_rank INTEGER DEFAULT 0
    );
    """
    followups_query = """
    CREATE TABLE IF NOT EXISTS followups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id INTEGER,
        notes TEXT,
        due_date DATETIME,
        completed BOOLEAN DEFAULT 0,
        FOREIGN KEY(job_id) REFERENCES jobs(id)
    );
    """
    with get_connection() as conn:
        conn.execute(query)
        
        # Add new columns gracefully for existing databases
        for col, col_def in [
            ("recommendation_tier", "TEXT DEFAULT 'Unknown'"),
            ("india_eligible", "BOOLEAN DEFAULT 0"),
            ("location_type", "TEXT DEFAULT 'Unknown'"),
            ("work_mode", "TEXT DEFAULT 'Unknown'"),
            ("job_category", "TEXT DEFAULT 'Unknown'"),
            ("url_status", "TEXT DEFAULT 'unchecked'"),
            ("pre_ai_rank", "INTEGER DEFAULT 0"),
            ("company_signal", "TEXT DEFAULT 'Unknown'"),
            ("ppo_signal", "TEXT DEFAULT 'Unknown'"),
            ("ppo_evidence", "TEXT DEFAULT ''"),
            ("noc_confidence", "TEXT DEFAULT 'Unknown'"),
            ("internship_duration", "TEXT DEFAULT 'Unknown'"),
            ("timeline_fit", "TEXT DEFAULT 'Unknown'"),
            ("stipend_tier", "TEXT DEFAULT 'Unknown'"),
            ("career_priority", "INTEGER DEFAULT 0")
        ]:
            try:
                conn.execute(f"ALTER TABLE jobs ADD COLUMN {col} {col_def}")
            except sqlite3.OperationalError:
                pass

        conn.execute(cache_query)
        conn.execute(followups_query)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_status ON jobs(status);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_created_at ON jobs(created_at);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_company ON jobs(company);")

def get_cached_company(company_name, max_days=30):
    query = f"""
    SELECT industry, products, size, remote_policy, tech_stack, summary 
    FROM company_cache 
    WHERE LOWER(company_name) = LOWER(?)
    AND last_updated >= datetime('now', '-{max_days} days')
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (company_name,))
        row = cursor.fetchone()
        
    if row:
        import json
        try:
            tech_stack = json.loads(row[4]) if row[4] else []
        except:
            tech_stack = []
        return {
            "industry": row[0],
            "products": row[1],
            "size": row[2],
            "remote_policy": row[3],
            "tech_stack": tech_stack,
            "summary": row[5]
        }
    return None

def save_cached_company(company_name, data):
    import json
    query = """
    INSERT INTO company_cache (
        company_name, industry, products, size, remote_policy, tech_stack, summary, last_updated
    ) VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
    ON CONFLICT(company_name) DO UPDATE SET
        industry=excluded.industry,
        products=excluded.products,
        size=excluded.size,
        remote_policy=excluded.remote_policy,
        tech_stack=excluded.tech_stack,
        summary=excluded.summary,
        last_updated=CURRENT_TIMESTAMP
    """
    with get_connection() as conn:
        conn.execute(query, (
            company_name,
            data.get("industry", ""),
            data.get("products", ""),
            data.get("size", ""),
            data.get("remote_policy", ""),
            json.dumps(data.get("tech_stack", [])),
            data.get("summary", "")
        ))


from app.utils.text import normalize_company_name, normalize_title, clean_url

def remove_duplicates(jobs):
    seen_keys = set()
    seen_urls = set()
    unique_jobs = []

    for job in jobs:
        job.url = clean_url(job.url)
        key = (
            normalize_title(job.title),
            normalize_company_name(job.company),
            (job.location or "").strip().lower()
        )

        if key not in seen_keys and (not job.url or job.url not in seen_urls):
            seen_keys.add(key)
            if job.url:
                seen_urls.add(job.url)
            unique_jobs.append(job)

    return unique_jobs


def get_existing_keys():
    if not DB_FILE.exists():
        return set()

    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT title, company, COALESCE(location, '') FROM jobs
        """)
        rows = cursor.fetchall()

    return set((normalize_title(row[0]), normalize_company_name(row[1]), row[2].strip().lower()) for row in rows)

def get_existing_urls():
    if not DB_FILE.exists():
        return set()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT url FROM jobs WHERE url IS NOT NULL AND url != ''")
        return set(clean_url(row[0]) for row in cursor.fetchall() if row[0])

def get_new_jobs(jobs):
    existing_keys = get_existing_keys()
    existing_urls = get_existing_urls()

    new_jobs = []

    for job in jobs:
        c_url = clean_url(job.url)
        key = (
            normalize_title(job.title),
            normalize_company_name(job.company),
            (job.location or "").strip().lower()
        )

        if key not in existing_keys and (not c_url or c_url not in existing_urls):
            new_jobs.append(job)

    return new_jobs


def get_pending_jobs():
    """Retrieve jobs from the database that are marked as pending for AI analysis."""
    from app.models import Job
    query = """
        SELECT title, company, location, url, description, source, 
               quality_score, priority_score, recommendation_tier,
               match_score, eligible_2028, fresher_friendly, should_apply,
               required_skills, preferred_skills, missing_skills,
               ai_reason, ai_provider, ai_analysis_status, id,
               india_eligible, location_type, work_mode, job_category, created_at,
               company_signal, ppo_signal, ppo_evidence, noc_confidence, internship_duration,
               timeline_fit, stipend_tier, career_priority
        FROM jobs
        WHERE ai_analysis_status = 'pending'
          AND (url_status IS NULL OR url_status NOT IN ('closed', 'expired', '404', 'dead'))
          AND (status IS NULL OR status NOT IN ('hidden', 'closed', 'expired'))
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query)
        rows = cursor.fetchall()
        
    pending_jobs = []
    for row in rows:
        job = Job(
            title=row[0],
            company=row[1],
            location=row[2],
            url=row[3],
            description=row[4],
            source=row[5]
        )
        job.quality_score = row[6]
        job.priority_score = row[7]
        job.recommendation_tier = row[8]
        job.match_score = row[9]
        job.eligible_2028 = bool(row[10])
        job.fresher_friendly = bool(row[11])
        job.should_apply = bool(row[12])
        job.required_skills = json.loads(row[13]) if row[13] else []
        job.preferred_skills = json.loads(row[14]) if row[14] else []
        job.missing_skills = json.loads(row[15]) if row[15] else []
        job.ai_reason = row[16]
        job.ai_provider = row[17]
        job.ai_analysis_status = row[18]
        job.id = row[19]
        job.india_eligible = bool(row[20])
        job.location_type = row[21]
        job.work_mode = row[22]
        job.job_category = row[23]
        job.created_at = row[24]
        job.company_signal = row[25]
        job.ppo_signal = row[26]
        job.ppo_evidence = row[27]
        job.noc_confidence = row[28]
        job.internship_duration = row[29]
        job.timeline_fit = row[30]
        job.stipend_tier = row[31]
        job.career_priority = row[32]
        
        pending_jobs.append(job)
        
    return pending_jobs

def save_jobs(jobs):
    if not jobs:
        return

    insert_query = """
    INSERT INTO jobs (
        title, company, location, url, source, description,
        quality_score, match_score, priority_score, eligible_2028, fresher_friendly, should_apply,
        required_skills, preferred_skills, missing_skills, ai_reason, ai_provider, ai_analysis_status,
        recommendation_tier, india_eligible, location_type, work_mode, job_category, url_status, pre_ai_rank,
        company_signal, ppo_signal, ppo_evidence, noc_confidence, internship_duration, timeline_fit, stipend_tier, career_priority
    ) VALUES (
        ?, ?, ?, ?, ?, ?,
        ?, ?, ?, ?, ?, ?,
        ?, ?, ?, ?, ?, ?,
        ?, ?, ?, ?, ?, ?, ?,
        ?, ?, ?, ?, ?, ?, ?, ?
    )
    ON CONFLICT(url) DO UPDATE SET
        match_score       = excluded.match_score,
        priority_score    = excluded.priority_score,
        eligible_2028     = excluded.eligible_2028,
        fresher_friendly  = excluded.fresher_friendly,
        should_apply      = excluded.should_apply,
        required_skills   = excluded.required_skills,
        preferred_skills  = excluded.preferred_skills,
        missing_skills    = excluded.missing_skills,
        ai_reason         = excluded.ai_reason,
        ai_provider       = excluded.ai_provider,
        ai_analysis_status = excluded.ai_analysis_status,
        recommendation_tier = excluded.recommendation_tier,
        india_eligible    = excluded.india_eligible,
        location_type     = excluded.location_type,
        work_mode         = excluded.work_mode,
        job_category      = excluded.job_category,
        url_status        = excluded.url_status,
        pre_ai_rank       = excluded.pre_ai_rank,
        company_signal    = excluded.company_signal,
        ppo_signal        = excluded.ppo_signal,
        ppo_evidence      = excluded.ppo_evidence,
        noc_confidence    = excluded.noc_confidence,
        internship_duration = excluded.internship_duration,
        timeline_fit      = excluded.timeline_fit,
        stipend_tier      = excluded.stipend_tier,
        career_priority   = excluded.career_priority
    WHERE jobs.ai_analysis_status = 'pending'
    """

    data = []
    for job in jobs:
        data.append((
            job.title,
            job.company,
            job.location,
            job.url,
            job.source,
            job.description,

            getattr(job, "quality_score", 0),
            getattr(job, "match_score", 0),
            getattr(job, "priority_score", 0),

            job.eligible_2028,
            job.fresher_friendly,
            job.should_apply,

            json.dumps(job.required_skills) if hasattr(job, "required_skills") else "[]",
            json.dumps(job.preferred_skills) if hasattr(job, "preferred_skills") else "[]",
            json.dumps(job.missing_skills) if hasattr(job, "missing_skills") else "[]",

            job.ai_reason,
            getattr(job, "ai_provider", "none"),
            getattr(job, "ai_analysis_status", "pending"),
            
            getattr(job, "recommendation_tier", "Unknown"),
            getattr(job, "india_eligible", None),
            getattr(job, "location_type", "Unknown"),
            getattr(job, "work_mode", "Unknown"),
            getattr(job, "job_category", "Unknown"),
            getattr(job, "url_status", "unchecked"),
            getattr(job, "pre_ai_rank", 0),
            getattr(job, "company_signal", "Unknown"),
            getattr(job, "ppo_signal", "Unknown"),
            getattr(job, "ppo_evidence", ""),
            getattr(job, "noc_confidence", "Unknown"),
            getattr(job, "internship_duration", "Unknown"),
            getattr(job, "timeline_fit", "Unknown"),
            getattr(job, "stipend_tier", "Unknown"),
            getattr(job, "career_priority", 0)
        ))

    with get_connection() as conn:
        conn.executemany(insert_query, data)

def archive_old_jobs(days=30):
    query = f"""
    UPDATE jobs
    SET status = 'Archive'
    WHERE status = 'New' 
    AND created_at <= datetime('now', '-{days} days')
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query)
        return cursor.rowcount

def update_job_status(job_id, status):
    query = "UPDATE jobs SET status = ? WHERE id = ?"
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (status, job_id))
        return cursor.rowcount > 0

def add_followup(job_id, notes, due_date):
    query = "INSERT INTO followups (job_id, notes, due_date) VALUES (?, ?, ?)"
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (job_id, notes, due_date))
        return cursor.lastrowid

def get_followups(pending_only=True):
    query = """
        SELECT f.id, f.job_id, f.notes, f.due_date, f.completed, j.title, j.company, j.url
        FROM followups f
        JOIN jobs j ON f.job_id = j.id
    """
    if pending_only:
        query += " WHERE f.completed = 0"
    query += " ORDER BY f.due_date ASC"
    
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

def get_jobs_by_status(status):
    query = "SELECT * FROM jobs WHERE status = ? ORDER BY created_at DESC"
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (status,))
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

def get_job_by_id(job_id):
    query = "SELECT * FROM jobs WHERE id = ?"
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (job_id,))
        row = cursor.fetchone()
        if row:
            columns = [column[0] for column in cursor.description]
            return dict(zip(columns, row))
        return None

def get_pipeline_stats():
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM jobs")
        total = cursor.fetchone()[0]
        
        cursor.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status")
        status_counts = dict(cursor.fetchall())
        
        return {
            "total_jobs_in_db": total,
            "status_breakdown": status_counts
        }

def search_jobs(search_query):
    query = """
        SELECT * FROM jobs 
        WHERE title LIKE ? OR description LIKE ? OR company LIKE ?
        ORDER BY created_at DESC LIMIT 50
    """
    like_query = f"%{search_query}%"
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (like_query, like_query, like_query))
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

def get_recent_passed_jobs(hours=24):
    """Return jobs that passed the final gate from the last N hours."""
    query = """
        SELECT * FROM jobs 
        WHERE recommendation_tier IN ('Strong', 'Good', 'Possible') AND created_at >= datetime('now', '-{} hours')
        ORDER BY priority_score DESC, created_at DESC
    """.format(int(hours))
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

def get_recent_relevant_jobs(hours=24):
    """Return all jobs that were fetched recently and saved as relevant (passed pre-AI filter)."""
    query = """
        SELECT * FROM jobs 
        WHERE created_at >= datetime('now', '-{} hours')
          AND (url_status IS NULL OR url_status NOT IN ('closed', 'expired', '404', 'dead'))
          AND (status IS NULL OR status NOT IN ('hidden', 'closed', 'expired'))
        ORDER BY priority_score DESC, created_at DESC
    """.format(int(hours))
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def retry_failed_jobs():
    """
    Reset jobs with ai_analysis_status = 'failed' or 'description_failed' back to 'pending'
    so the next pipeline run will attempt them again.
    
    IMPORTANT: This resets only ai_analysis_status and ai_provider.
    It does NOT delete job records or application history (Applied, Interview, etc.).
    Only resets jobs whose status is still 'New' — never touches Applied/Saved/Interview/Offer.
    
    Returns the count of jobs reset.
    """
    query = """
        UPDATE jobs
        SET ai_analysis_status = 'pending',
            ai_provider = '',
            ai_reason = '',
            match_score = 0,
            priority_score = 0,
            should_apply = 0,
            recommendation_tier = 'Unknown'
        WHERE status = 'New'
          AND ai_analysis_status IN ('failed', 'description_failed')
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query)
        return cursor.rowcount

def get_startup_jobs():
    from app.config.manager import config
    from app.utils.text import normalize_company_name
    
    startups_cfg = config.load("startups.yaml") or {}
    startup_list = [normalize_company_name(s.get("company", "")) for s in startups_cfg.get("startups", [])]
    
    query = "SELECT * FROM jobs ORDER BY created_at DESC LIMIT 500"
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query)
        columns = [column[0] for column in cursor.description]
        jobs = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
    startups = []
    for job in jobs:
        if "yc" in (job.get("source") or "").lower():
            startups.append(job)
        elif normalize_company_name(job.get("company", "")) in startup_list:
            startups.append(job)
            
    return startups[:50]

def complete_followup(followup_id):
    query = "UPDATE followups SET completed = 1 WHERE id = ?"
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (followup_id,))
        return cursor.rowcount > 0

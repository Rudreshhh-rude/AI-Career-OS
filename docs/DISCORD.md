# AI Career OS — Discord Bot & Slash Commands

## Overview
The Discord interface serves as the primary user dashboard for AI Career OS. Implemented using `discord.py` app commands ([app/discord_bot/cogs/jobs.py](file:///c:/PROJECTS/AI-Career-OS/app/discord_bot/cogs/jobs.py#L103)), the bot interacts directly with SQLite (`data/jobs.db`).

All discovery commands function **100% independently of AI providers**.

---

## Command Reference Table

| Command | Purpose | Database Query / Operation | Displays | Modifies DB? | AI Required? |
| :--- | :--- | :--- | :--- | :---: | :---: |
| `/jobs-today` | View jobs discovered in last 24h | `SELECT * FROM jobs WHERE created_at >= datetime('now', '-24 hours')` | Tier breakdown & job embeds with pre-AI rank / priority score. | No | No |
| `/jobs-category` | Filter jobs by technical category | `SELECT * FROM jobs WHERE job_category LIKE '%<category>%'` | Top 20 relevant jobs matching category. | No | No |
| `/jobs-search` | Search by title or company | `SELECT * FROM jobs WHERE title LIKE '%query%' OR company LIKE '%query%'` | Matching job embeds. | No | No |
| `/job-view` | View full details of specific job | `SELECT * FROM jobs WHERE id = ?` | Full job description, match score, skill gaps, & interview prep. | No | No |
| `/job-assets` | Retrieve generated application assets | File system check `data/applications/{company}_{title}/` | Generated `.md` files (`cover_letter`, `cold_email`, `resume_notes`). | No | No |
| `/job-update` | Update job application status | `UPDATE jobs SET status = ? WHERE id = ?` | Confirmation message & status update. | **Yes** | No |

---

## Detailed Command Behavior

### 1. `/jobs-today`
- **Query**: Filters jobs ingested within the last 24 hours. Excludes closed/expired/hidden jobs.
- **Display**: Summarizes count by tier (`Strong`, `Good`, `Possible`, `Pending AI`), then outputs up to 8 top-ranked job embeds.
- **Sorting Logic**: If AI analyzed, sorts by `priority_score DESC`. If pending, sorts by `pre_ai_rank DESC`.

### 2. `/jobs-category`
- **Options**: `Internship`, `AI/ML`, `Software Engineering`, `Research`, `Embedded/ECE`, `New Grad`, `Startup`, `India`, `Remote`.
- **Query**: Filters using `job_category LIKE ?` or `india_eligible = 1` or `location_type LIKE '%Remote%'`.
- **Display**: Displays top 20 matching jobs.

### 3. `/job-view [job_id]`
- **Query**: Fetches record by integer `id`.
- **Display**: Renders rich embed showing match score, tier, 2028 eligibility, India eligibility, skill gaps, interview prep topics, and application link.

### 4. `/job-assets [job_id]`
- **Operation**: Converts job title and company into clean path slug `data/applications/{safe_company}_{safe_title}/`.
- **Display**: Uploads generated `cover_letter.md`, `cold_email.md`, `resume_notes.md`, and `README.md` directly into the Discord channel.
- **Missing Data Handling**: If assets directory does not exist or is empty, returns an informative message indicating assets have not been generated yet.

### 5. `/job-update [job_id] [status]`
- **Choices**: `Saved`, `Applied`, `Rejected`, `Interview`, `Offer`, `Archive`.
- **Mutation**: Updates `status` column in SQLite. Triggers Discord action notification.

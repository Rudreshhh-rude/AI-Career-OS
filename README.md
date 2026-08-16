
# AI Career OS

**Autonomous, Local-First Job Intelligence & Application Tracking Platform**

AI Career OS is an intelligent, local-first platform designed to discover, score, rank, and track early-career Software Engineering, AI/ML, AI Research, and Embedded/ECE opportunities across enterprise ATS portals (Workday, Greenhouse, Ashby, Lever) and regional portals (Unstop, eLitmus, Internshala, GeeksforGeeks).

---

## Key Guarantees & Architecture

- **Local-First & Privacy-Focused**: Single source of truth is local SQLite (`data/jobs.db`).
- **AI Independence**: Job discovery, normalization, deduplication, rule matching, pre-AI scoring, India-eligibility filtering, SQLite persistence, Discord queries, and Google Sheets sync operate **100% deterministically without calling external AI APIs**.
- **Multi-Provider AI Fallback**: Secondary deep job analysis and application asset generation use a resilient provider fallback system (Gemini, Groq) with daily quota capping and automatic cooldowns.
- **Idempotent Presentation Layers**: Real-time Discord bot interface and Google Sheets sync layer (`app/sync_sheets.py`) with zero SQLite data mutations.

---

## Core Documentation

Explore the detailed system specifications in the `docs/` directory:

1. **[System Architecture](docs/ARCHITECTURE.md)** — Architectural design, system layers, and AI-independence guarantees.
2. **[System Map & Sitemap](docs/SYSTEM_MAP.md)** — Component lookup matrix mapping modules to their specific architectural layer.
3. **[Discovery Pipeline](docs/DISCOVERY_PIPELINE.md)** — ATS connectors (Workday, Greenhouse, Ashby, Lever, etc.), normalization, and deduplication.
4. **[AI Pipeline Architecture](docs/AI_PIPELINE.md)** — Provider routing (Gemini, Groq), quota budget management, and match scoring.
5. **[Database Schema](docs/DATABASE.md)** — SQLite schema (`jobs.db`), index optimizations, and `db_handler` reference.
6. **[Discord Bot Guide](docs/DISCORD.md)** — Bot architecture, slash commands (`/jobs`, `/search`, `/stats`), and UI components.
7. **[Resume & Brief Generator](docs/RESUME_ASSISTANCE.md)** — Application asset creation pipeline and `config/resume.md` parsing.
8. **[Technical Defense & Interview Guide](docs/INTERVIEW_GUIDE.md)** — Engineering decisions, trade-offs, and candidate defense preparation.

---

## Setup & Quickstart

### 1. Prerequisites
- Python 3.10+
- Git

### 2. Installation
Clone the repository and install dependencies:
```bash
git clone https://github.com/Rudreshhh-rude/AI-Career-OS.git
cd AI-Career-OS
pip install -r requirements.txt
```

### 3. Environment Configuration
Create a `.env` file in the project root or use `config/.env`:
```env
# AI Providers (Optional - Secondary Analysis Only)
GEMINI_API_KEY=your_gemini_key
GROQ_API_KEY=your_groq_key

# Discord Bot (Optional - Notification Interface)
DISCORD_BOT_TOKEN=your_discord_token

# Google Sheets Sync (Optional - Presentation Layer)
GOOGLE_SPREADSHEET_ID=your_spreadsheet_id
GOOGLE_SHEETS_CREDENTIALS_FILE=config/google_credentials.json
```

---

## Daily User Workflow

### Step 1: Run Job Discovery & Pre-AI Scoring
Discover new opportunities across all configured ATS platforms and score them deterministically:
```bash
python -m app.main
```

### Step 2: Sync to Live Google Sheet Dashboard
Push India-eligible roles sorted by highest Pre-AI score to your Google Spreadsheet:
```bash
python -m app.sync_sheets
```

### Step 3: Run Interactive Discord Bot
Start the Discord bot to query opportunities via slash commands (`/jobs`, `/search`, `/stats`):
```bash
python -m app.discord_bot.bot
```

### Step 4: Verify Live ATS Boards (Read-Only)
Run live verification tests against ATS endpoints without modifying the database:
```bash
python scripts/verify_new_sources_live.py
```

---

## Verification & Testing

Run the full pytest suite to verify system integrity across all 180+ tests:
```bash
python -m pytest tests/
```

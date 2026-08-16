import os
import discord
from dotenv import load_dotenv
from collections import Counter

load_dotenv("config/.env")

TOKEN = os.getenv("DISCORD_BOT_TOKEN")
FALLBACK_CHANNEL_ID = os.getenv("CHANNEL_ID")

CHANNEL_INDIA_ID = os.getenv("CHANNEL_INDIA_ID")
CHANNEL_FOREIGN_ID = os.getenv("CHANNEL_FOREIGN_ID")
CHANNEL_AI_ID = os.getenv("CHANNEL_AI_ID")
CHANNEL_ACTION_ID = os.getenv("CHANNEL_ACTION_ID")
CHANNEL_RESUME_ID = os.getenv("CHANNEL_RESUME_ID")

async def send_message_to_channel(channel_id, message, files=None):
    if not channel_id or not TOKEN:
        return
        
    import aiohttp
    import asyncio
    
    headers = {
        "Authorization": f"Bot {TOKEN}",
        "Content-Type": "application/json"
    }
    
    url = f"https://discord.com/api/v10/channels/{channel_id}/messages"
    
    max_retries = 3
    retry_delay = 1.0

    async with aiohttp.ClientSession() as session:
        for attempt in range(max_retries):
            if not files:
                payload = {"content": message[:1999]}
                async with session.post(url, headers=headers, json=payload) as resp:
                    if resp.status in (200, 204):
                        return
                    elif resp.status == 429:
                        try:
                            # Discord specifies retry-after in seconds, sometimes as a float.
                            resp_json = await resp.json()
                            retry_after = float(resp_json.get("retry_after", retry_delay))
                        except Exception:
                            retry_after = retry_delay
                            
                        # Respect the wait time
                        if attempt < max_retries - 1:
                            await asyncio.sleep(retry_after)
                            continue
                        else:
                            print(f"Failed to send message to {channel_id} after {max_retries} retries (Rate Limited).")
                    else:
                        print(f"Failed to send message to {channel_id}. Status: {resp.status}")
                        return
            else:
                # Send with files logic omitted as before
                return

def format_discovery_job(job):
    # Determine type
    job_type = "Internship/New Grad" if getattr(job, 'fresher_friendly', False) or 'intern' in getattr(job, 'job_category', '').lower() else "Full-time"
    india_status = "Yes" if getattr(job, 'india_eligible', False) else "No"
    
    msg = f"**Company:** {job.company}\n"
    msg += f"**Role:** {job.title}\n"
    msg += f"**Location:** {job.location}\n"
    msg += f"**Work mode:** {job.work_mode}\n"
    msg += f"**Category:** {job.job_category}\n"
    msg += f"**Type:** {job_type}\n"
    msg += f"**India eligible:** {india_status}\n"
    
    if getattr(job, 'ppo_signal', 'Unknown') != 'Unknown':
        msg += f"**PPO:** {job.ppo_signal}\n"
        
    msg += f"**Priority:** {getattr(job, 'career_priority', getattr(job, 'pre_ai_rank', 0))} (Pre-AI: {getattr(job, 'pre_ai_rank', 0)})\n"
    msg += f"**Source:** {job.source}\n\n"
    msg += f"**Apply:** <{job.url}>\n"
    return msg

async def notify_discovery_india(jobs):
    if not jobs:
        return
    for job in jobs:
        msg = "🇮🇳 **NEW INDIA OPPORTUNITY**\n\n" + format_discovery_job(job)
        await send_message_to_channel(CHANNEL_INDIA_ID, msg)

async def notify_discovery_foreign(jobs):
    if not jobs:
        return
    for job in jobs:
        msg = "🌎 **NEW FOREIGN OPPORTUNITY**\n\n" + format_discovery_job(job)
        await send_message_to_channel(CHANNEL_FOREIGN_ID, msg)

async def notify_daily_discovery_report(scanned, deduplicated, relevant, persisted, ai_analyzed, pending_ai, india, remote_india, remote_global, us, europe, other, ai_ml, swe, research, embedded, startup, internship):
    msg = f"📊 **DAILY CAREER OPPORTUNITY REPORT**\n\n"
    msg += f"Discovered: {scanned}\n"
    msg += f"Deduplicated: {deduplicated}\n"
    msg += f"Relevant: {relevant}\n"
    msg += f"Persisted: {persisted}\n"
    msg += f"AI analyzed: {ai_analyzed}\n"
    msg += f"Pending AI: {pending_ai}\n\n"
    msg += f"━━━━━━━━━━━━━━━━━━━━\n\n"
    msg += f"🇮🇳 **INDIA**\n\nIndia: {india}\nRemote-India: {remote_india}\n\n"
    msg += f"━━━━━━━━━━━━━━━━━━━━\n\n"
    msg += f"🌎 **FOREIGN**\n\nRemote-Global: {remote_global}\nUS: {us}\nEurope: {europe}\nOther: {other}\n\n"
    msg += f"━━━━━━━━━━━━━━━━━━━━\n\n"
    msg += f"**OPPORTUNITY CATEGORIES**\n\n"
    msg += f"🤖 AI/ML: {ai_ml}\n"
    msg += f"💻 SWE: {swe}\n"
    msg += f"🔬 Research: {research}\n"
    msg += f"⚡ Embedded/ECE: {embedded}\n"
    msg += f"🚀 Startup: {startup}\n"
    msg += f"🎓 Internship: {internship}\n"
    
    # Send report to both discovery channels as a daily digest
    await send_message_to_channel(CHANNEL_INDIA_ID, msg)

async def notify_ai_analyzed(jobs):
    if not jobs:
        return
    
    # Send all analyzed jobs in grouped messages
    strong_jobs = [j for j in jobs if getattr(j, 'recommendation_tier', '') == "Strong"]
    good_jobs = [j for j in jobs if getattr(j, 'recommendation_tier', '') == "Good"]
    possible_jobs = [j for j in jobs if getattr(j, 'recommendation_tier', '') == "Possible"]
    reject_jobs = [j for j in jobs if getattr(j, 'recommendation_tier', '') == "Reject"]
    
    def format_ai_job(j, emoji, tier_name):
        geo = "🇮🇳 INDIA" if getattr(j, 'india_eligible', False) else "🌎 FOREIGN"
        msg = f"{emoji} **{tier_name}** ({geo})\n"
        msg += f"**Company:** {j.company}\n**Role:** {j.title}\n**Location:** {j.location}\n"
        
        if tier_name != "REJECT":
            msg += f"**Match:** {getattr(j, 'match_score', 0)}\n\n"
            msg += f"**Why:**\n{getattr(j, 'ai_reason', 'N/A')}\n\n"
            req = ", ".join(getattr(j, 'required_skills', [])) if getattr(j, 'required_skills', []) else "None listed"
            msg += f"**Required:**\n{req}\n\n"
            
            miss = ", ".join(getattr(j, 'missing_skills', [])) if getattr(j, 'missing_skills', []) else "None"
            msg += f"**Skill gaps:**\n{miss}\n\n"
            msg += f"**Apply:**\n<{j.url}>\n"
        else:
            msg += f"**Why:** {getattr(j, 'ai_reason', 'N/A')}\n"
        return msg + "\n"

    messages = []
    
    if strong_jobs or good_jobs or possible_jobs or reject_jobs:
        messages.append("🤖 **AI ANALYZED**\n\n")
        
    for j in strong_jobs:
        messages.append(format_ai_job(j, "🟢", "STRONG"))
    for j in good_jobs:
        messages.append(format_ai_job(j, "🔵", "GOOD"))
    for j in possible_jobs:
        messages.append(format_ai_job(j, "🟡", "POSSIBLE"))
    for j in reject_jobs:
        messages.append(format_ai_job(j, "🔴", "REJECT"))
        
    # Send in batches to avoid 2000 char limit
    current_msg = ""
    for m in messages:
        if len(current_msg) + len(m) > 1900:
            await send_message_to_channel(CHANNEL_AI_ID, current_msg)
            current_msg = m
        else:
            current_msg += m
    if current_msg:
        await send_message_to_channel(CHANNEL_AI_ID, current_msg)

async def notify_action(msg):
    await send_message_to_channel(CHANNEL_ACTION_ID, f"🎯 **ACTION UPDATE**\n{msg}")

async def notify_resume_message(msg):
    await send_message_to_channel(CHANNEL_RESUME_ID, msg)

async def notify_resume_batch(jobs):
    if not jobs:
        return
        
    messages = []
    
    for job in jobs:
        if not job.assets:
            continue
            
        safe_title = "".join(c if c.isalnum() or c.isspace() else "_" for c in job.title).replace(" ", "_")
        safe_company = "".join(c if c.isalnum() or c.isspace() else "_" for c in job.company).replace(" ", "_")
        dir_path = f"data/applications/{safe_company}_{safe_title}"
        
        if job.assets.get("placeholder_error"):
            messages.append(f"⚠️ **ACTION REQUIRED**\nPlaceholder 'John Doe' detected for **{job.company}** - **{job.title}**. Update `config/resume.md` to generate real assets.\n")
        else:
            geo = "🇮🇳 India" if getattr(job, 'india_eligible', False) else "🌎 Foreign"
            messages.append(f"📄 **RESUME / APPLICATION ASSISTANCE**\n\n{geo}\n**Company:** {job.company}\n**Role:** {job.title}\nAssets ready in `{dir_path}/`\n")

    # Send in batches to avoid 2000 char limit
    current_msg = ""
    for m in messages:
        if len(current_msg) + len(m) > 1900:
            await send_message_to_channel(CHANNEL_RESUME_ID, current_msg)
            current_msg = m
        else:
            current_msg += m
            
    if current_msg:
        await send_message_to_channel(CHANNEL_RESUME_ID, current_msg)
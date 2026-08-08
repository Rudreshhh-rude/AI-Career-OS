import os
import discord
from dotenv import load_dotenv
from collections import Counter

load_dotenv("config/.env")

TOKEN = os.getenv("DISCORD_BOT_TOKEN")
CHANNEL_ID = int(os.getenv("CHANNEL_ID"))


async def send_messages(messages):
    import aiohttp
    
    headers = {
        "Authorization": f"Bot {TOKEN}",
        "Content-Type": "application/json"
    }
    
    url = f"https://discord.com/api/v10/channels/{CHANNEL_ID}/messages"
    
    async with aiohttp.ClientSession() as session:
        for message in messages:
            if message.strip():
                payload = {"content": message[:1999]}
                async with session.post(url, headers=headers, json=payload) as resp:
                    if resp.status not in (200, 204):
                        print(f"Failed to send message. Status: {resp.status}")
        print("Messages sent via REST API.")


def get_grouped_messages(jobs):
    companies = {}
    for job in jobs:
        companies.setdefault(job.company, []).append(job)
        
    messages = []
    for company, comp_jobs in companies.items():
        msg = f" [NEW] **{company}**\n\n{len(comp_jobs)} new jobs\n\n"
        for job in comp_jobs:
            priority = getattr(job, 'priority_score', 0)
            tier = getattr(job, 'recommendation_tier', 'Unknown')
            tier_emoji = {"Strong": "🟢", "Good": "🔵", "Possible": "🟡"}.get(tier, "⚪")
            msg += f" {tier_emoji} **{job.title}** (Priority: {priority}% | Match: {job.match_score}%)\n"
            msg += f"   <{job.url}>\n"
            
            e2028 = "✅" if getattr(job, 'eligible_2028', False) else "❌"
            india = "🇮🇳" if getattr(job, 'india_eligible', False) else ""
            fresher = "✅" if getattr(job, 'fresher_friendly', False) else "❌"
            msg += f"   2028 Eligible: {e2028} | Fresher Friendly: {fresher} | {india} Exp: {getattr(job, 'experience', 'Unknown')}\n"
            
            if getattr(job, 'required_skills', None):
                msg += f"   Required: {', '.join(job.required_skills)}\n"
            if getattr(job, 'missing_skills', None):
                msg += f"   Missing: {', '.join(job.missing_skills)}\n"
                
            if getattr(job, 'ai_reason', None):
                msg += f"   Why: {job.ai_reason}\n"
                
            if job.assets:
                msg += f"   *(Assets generated and saved)*\n"
            msg += "\n"
        messages.append(msg)
    return messages


def get_digest_message(scanned_count, relevant_count, ai_success_jobs, final_jobs, rate_limited_count=0, ai_failed_count=0, backlog_count=0):
    apps_ready = len([j for j in final_jobs if getattr(j, 'assets', None)])

    msg = f" 📅 **Daily Career Report**\n\n"
    msg += f" Discovered: {scanned_count}\n"
    msg += f" Relevant: {relevant_count}\n"
    analyzed_total = len(ai_success_jobs) + rate_limited_count + ai_failed_count
    msg += f" Selected for AI: {analyzed_total}\n"
    msg += f" AI Analyzed: {len(ai_success_jobs)}\n"
    if backlog_count > 0:
        msg += f" 📋 Backlog (pending next run): {backlog_count}\n"
    if rate_limited_count > 0:
        msg += f" ⚠️ {rate_limited_count} jobs skipped due to AI rate limits (will retry).\n"
    if ai_failed_count > 0:
        msg += f" ❌ {ai_failed_count} jobs failed AI analysis (will retry).\n"
    msg += f"\n"

    # Group by tiers
    strong_jobs = [j for j in final_jobs if getattr(j, 'recommendation_tier', '') == "Strong"]
    good_jobs = [j for j in final_jobs if getattr(j, 'recommendation_tier', '') == "Good"]
    possible_jobs = [j for j in final_jobs if getattr(j, 'recommendation_tier', '') == "Possible"]

    # Format a helper for job rendering
    def format_job(j):
        miss = ", ".join(j.missing_skills) if getattr(j, 'missing_skills', None) else "None"
        pri = getattr(j, 'priority_score', 0)
        reason = getattr(j, 'ai_reason', 'N/A')
        asset_note = " 📄 (Assets Generated)" if getattr(j, 'assets', None) else ""
        india_note = " 🇮🇳" if getattr(j, 'india_eligible', False) else ""
        loc_type = getattr(j, 'location_type', '')
        if 'remote' in loc_type.lower():
            india_note += " 🌎"
        return f"**{j.title}** @ {j.company}{india_note}\nMatch: {getattr(j, 'match_score', 0)}% | Priority: {pri}{asset_note}\nMissing: {miss}\nWhy: {reason}\nApply: <{j.url}>\n\n"

    if strong_jobs:
        msg += "🟢 **STRONG MATCH**\n"
        for job in sorted(strong_jobs, key=lambda x: getattr(x, 'priority_score', 0), reverse=True):
            msg += format_job(job)

    if good_jobs:
        msg += "🔵 **GOOD MATCH**\n"
        for job in sorted(good_jobs, key=lambda x: getattr(x, 'priority_score', 0), reverse=True):
            msg += format_job(job)

    if possible_jobs:
        msg += "🟡 **POSSIBLE MATCH**\n"
        for job in sorted(possible_jobs, key=lambda x: getattr(x, 'priority_score', 0), reverse=True)[:5]:  # Limit possible to top 5
            msg += format_job(job)
        if len(possible_jobs) > 5:
            msg += f"... and {len(possible_jobs) - 5} more Possible matches in DB.\n\n"

    if not final_jobs:
        msg += " ℹ️ **No Strong/Good/Possible jobs found today.**\n\n"

    # Categories — covering all relevant dimensions
    india_count = len([j for j in final_jobs if getattr(j, 'india_eligible', False)])
    remote_count = len([j for j in final_jobs if 'remote' in getattr(j, 'location_type', '').lower() or getattr(j, 'work_mode', '').lower() == 'remote'])
    startup_count = len([j for j in final_jobs if getattr(j, 'is_startup', False)])
    research_count = len([j for j in final_jobs if 'research' in getattr(j, 'job_category', '').lower()])
    ai_ml_count = len([j for j in final_jobs if any(k in getattr(j, 'job_category', '').lower() for k in ['ai', 'ml'])])
    swe_count = len([j for j in final_jobs if any(k in getattr(j, 'job_category', '').lower() for k in ['software', 'intern', 'new_grad'])])
    hw_count = len([j for j in final_jobs if any(k in getattr(j, 'job_category', '').lower() for k in ['hardware', 'embedded'])])

    msg += "📊 **OPPORTUNITY CATEGORIES**\n"
    msg += f"🇮🇳 India Opportunities: {india_count}\n"
    msg += f"🌎 Remote / India-eligible: {remote_count}\n"
    msg += f"🚀 Startups: {startup_count}\n"
    msg += f"🔬 Research Roles: {research_count}\n"
    msg += f"🤖 AI/ML: {ai_ml_count}\n"
    msg += f"💻 Software Engineering: {swe_count}\n"
    msg += f"⚡ ECE/Embedded: {hw_count}\n"

    return msg


async def notify(scanned_count, relevant_count, ai_success_jobs, final_jobs, rate_limited_count=0, ai_failed_count=0, mode="digest", backlog_count=0):
    if not ai_success_jobs and not final_jobs and mode != "digest" and rate_limited_count == 0:
        return
        
    messages = []
    if mode == "digest":
        messages.append(get_digest_message(
            scanned_count, relevant_count, ai_success_jobs, final_jobs, 
            rate_limited_count=rate_limited_count, ai_failed_count=ai_failed_count,
            backlog_count=backlog_count
        ))
    else:
        messages = get_grouped_messages(final_jobs)
        
    await send_messages(messages)
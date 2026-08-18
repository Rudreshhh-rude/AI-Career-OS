import discord
from discord.ext import commands
from discord import app_commands
from app.discord_bot.bot import is_authorized
from app.utils.db_handler import get_recent_passed_jobs, get_job_by_id, update_job_status, search_jobs, get_startup_jobs, get_pending_jobs
from app.ranking.scorer import JobScorer
import json
import os

TIER_EMOJI = {"Strong": "🟢", "Good": "🔵", "Possible": "🟡", "Reject": "🔴"}
TIER_COLOR = {
    "Strong": discord.Color.green(),
    "Good": discord.Color.blue(),
    "Possible": discord.Color.gold(),
    "Reject": discord.Color.red(),
}

class JobActionsView(discord.ui.View):
    def __init__(self, job_id: int, url: str):
        super().__init__(timeout=None)
        self.job_id = job_id
        self.add_item(discord.ui.Button(label="Apply", url=url, style=discord.ButtonStyle.link))

    @discord.ui.button(label="Mark Applied", style=discord.ButtonStyle.success)
    async def mark_applied(self, interaction: discord.Interaction, button: discord.ui.Button):
        success = update_job_status(self.job_id, "Applied")
        if success:
            await interaction.response.send_message(f"✅ Job {self.job_id} marked as Applied.", ephemeral=True)
            from app.notifier import notify_action
            await notify_action(f"Job {self.job_id} marked as **Applied** by {interaction.user.name}.")
        else:
            await interaction.response.send_message("❌ Failed to update status.", ephemeral=True)

    @discord.ui.button(label="Reject", style=discord.ButtonStyle.danger)
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        success = update_job_status(self.job_id, "Rejected")
        if success:
            await interaction.response.send_message(f"🗑️ Job {self.job_id} marked as Rejected.", ephemeral=True)
            from app.notifier import notify_action
            await notify_action(f"Job {self.job_id} marked as **Rejected** by {interaction.user.name}.")
        else:
            await interaction.response.send_message("❌ Failed to update status.", ephemeral=True)

def create_job_embed(job: dict) -> discord.Embed:
    ai_status = job.get('ai_analysis_status', 'pending')
    
    if ai_status == 'pending':
        tier = "Pending AI"
        emoji = "⏳"
        color = discord.Color.light_gray()
    elif ai_status == 'success':
        tier = job.get('recommendation_tier', 'Unknown')
        emoji = TIER_EMOJI.get(tier, "⚪")
        color = TIER_COLOR.get(tier, discord.Color.blurple())
    else:
        tier = f"AI {ai_status.capitalize()}"
        emoji = "⚠️"
        color = discord.Color.orange()
        
    embed = discord.Embed(
        title=f"{emoji} {job['title']} @ {job['company']}",
        url=job['url'],
        color=color
    )
    embed.add_field(name="ID", value=str(job['id']), inline=True)
    embed.add_field(name="AI Tier", value=tier, inline=True)
    embed.add_field(name="Pre-AI Score", value=str(job.get('pre_ai_rank', 0)), inline=True)
    embed.add_field(name="Career Priority", value=str(job.get('career_priority', job.get('pre_ai_rank', 0))), inline=True)
    
    if job.get('company_signal') and job.get('company_signal') != 'Unknown':
        embed.add_field(name="Company Signal", value=job.get('company_signal'), inline=True)
    if job.get('noc_confidence') and job.get('noc_confidence') != 'Unknown':
        embed.add_field(name="NOC Confidence", value=job.get('noc_confidence'), inline=True)
    if job.get('internship_duration') and job.get('internship_duration') != 'Unknown':
        embed.add_field(name="Duration", value=job.get('internship_duration'), inline=True)
    if job.get('timeline_fit') and job.get('timeline_fit') != 'Unknown':
        embed.add_field(name="Timeline Fit", value=job.get('timeline_fit'), inline=True)
    if job.get('stipend_tier') and job.get('stipend_tier') != 'Unknown':
        embed.add_field(name="Stipend", value=job.get('stipend_tier'), inline=True)
        
    if job.get('ppo_signal') and job.get('ppo_signal') != 'Unknown':
        embed.add_field(name="PPO Signal", value=job.get('ppo_signal'), inline=True)
    
    if ai_status == 'success':
        embed.add_field(name="Match Score", value=f"{job.get('match_score', 0)}/100", inline=True)
        embed.add_field(name="Priority Score", value=f"{job.get('priority_score', 0)}/100", inline=True)
        
    embed.add_field(name="India Eligible", value="🇮🇳 Yes" if job.get('india_eligible') else "No", inline=True)
    
    loc_type = job.get('location_type', 'Unknown')
    work_mode = job.get('work_mode', 'Unknown')
    embed.add_field(name="Location Type", value=loc_type, inline=True)
    embed.add_field(name="Work Mode", value=work_mode, inline=True)
    embed.add_field(name="Category", value=job.get('job_category', 'Unknown'), inline=True)
    
    if ai_status == 'success':
        missing = job.get('missing_skills')
        if missing and missing != "[]":
            try:
                missing_list = json.loads(missing)
                if missing_list:
                    embed.add_field(name="Missing Skills", value=", ".join(missing_list[:6]), inline=False)
            except:
                pass
                
        reason = job.get('ai_reason')
        if reason:
            embed.add_field(name="AI Analysis", value=reason[:400], inline=False)
    else:
        embed.add_field(name="AI Analysis", value="*Not yet analyzed*", inline=False)
        
    return embed

class JobsCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="jobs-today", description="Show today's discovered jobs (AI analysis optional)")
    @app_commands.choices(filter_by=[
        app_commands.Choice(name="All new jobs", value="all"),
        app_commands.Choice(name="AI Strong only", value="Strong"),
        app_commands.Choice(name="AI Good only", value="Good"),
        app_commands.Choice(name="AI Possible only", value="Possible"),
        app_commands.Choice(name="Pending AI only", value="pending"),
    ])
    @is_authorized()
    async def jobs_today(self, interaction: discord.Interaction, filter_by: app_commands.Choice[str] = None):
        from app.utils.db_handler import get_recent_relevant_jobs
        jobs = get_recent_relevant_jobs(hours=24)
        if not jobs:
            await interaction.response.send_message("No qualifying jobs found in the last 24 hours.")
            return

        # Filter if specified
        filter_val = filter_by.value if filter_by else "all"
        if filter_val == "pending":
            jobs = [j for j in jobs if j.get('ai_analysis_status', 'pending') == 'pending']
        elif filter_val != "all":
            jobs = [j for j in jobs if j.get('recommendation_tier') == filter_val and j.get('ai_analysis_status') == 'success']

        if not jobs:
            await interaction.response.send_message(f"No jobs found matching filter '{filter_val}' in the last 24 hours.")
            return

        # Group for summary
        strong = [j for j in jobs if j.get('recommendation_tier') == 'Strong' and j.get('ai_analysis_status') == 'success']
        good = [j for j in jobs if j.get('recommendation_tier') == 'Good' and j.get('ai_analysis_status') == 'success']
        possible = [j for j in jobs if j.get('recommendation_tier') == 'Possible' and j.get('ai_analysis_status') == 'success']
        pending = [j for j in jobs if j.get('ai_analysis_status', 'pending') == 'pending']

        summary = f"**Today's Opportunities** ({len(jobs)} total)\n"
        summary += f"🟢 Strong: {len(strong)} | 🔵 Good: {len(good)} | 🟡 Possible: {len(possible)} | ⏳ Pending AI: {len(pending)}\n"
        await interaction.response.send_message(summary)

        # Show top jobs — prioritize by career_priority if pending, else priority_score
        def sort_key(j):
            if j.get('ai_analysis_status') == 'success':
                return (1, j.get('priority_score', 0))
            return (0, j.get('career_priority', 0))
            
        top_jobs = sorted(jobs, key=sort_key, reverse=True)

        for job in top_jobs[:8]:
            embed = create_job_embed(job)
            view = JobActionsView(job['id'], job['url'])
            await interaction.followup.send(embed=embed, view=view)

    @app_commands.command(name="jobs-category", description="Filter jobs by category")
    @app_commands.choices(category=[
        app_commands.Choice(name="Internship", value="internship"),
        app_commands.Choice(name="AI/ML", value="ai_ml"),
        app_commands.Choice(name="Software Engineering", value="software"),
        app_commands.Choice(name="Research", value="research"),
        app_commands.Choice(name="Startup", value="startup"),
        app_commands.Choice(name="India", value="india"),
        app_commands.Choice(name="Remote", value="remote"),
        app_commands.Choice(name="Embedded/ECE", value="hardware"),
        app_commands.Choice(name="New Grad", value="new_grad"),
    ])
    @is_authorized()
    async def jobs_category(self, interaction: discord.Interaction, category: app_commands.Choice[str]):
        from app.utils.db_handler import get_connection
        
        cat = category.value
        
        # Build query based on category
        with get_connection() as conn:
            cursor = conn.cursor()
            
            if cat == "india":
                cursor.execute("""
                    SELECT * FROM jobs 
                    WHERE (india_eligible = 1 OR india_eligible IS NULL)
                      AND (url_status IS NULL OR url_status NOT IN ('closed', 'expired', '404', 'dead'))
                      AND (status IS NULL OR status NOT IN ('hidden', 'closed', 'expired'))
                    ORDER BY career_priority DESC, created_at DESC LIMIT 20
                """)
            elif cat == "remote":
                cursor.execute("""
                    SELECT * FROM jobs 
                    WHERE (location_type LIKE '%Remote%' OR work_mode = 'Remote')
                      AND (url_status IS NULL OR url_status NOT IN ('closed', 'expired', '404', 'dead'))
                      AND (status IS NULL OR status NOT IN ('hidden', 'closed', 'expired'))
                    ORDER BY career_priority DESC, created_at DESC LIMIT 20
                """)
            else:
                # Category-based filter
                cat_map = {
                    "internship": "%Internship%",
                    "ai_ml": "%AI/ML%",
                    "software": "%SWE%",
                    "research": "%Research%",
                    "hardware": "%Embedded/ECE%",
                    "new_grad": "%New Grad%",
                    "startup": "%Startup%"
                }
                pattern = cat_map.get(cat, f"%{cat}%")
                cursor.execute("""
                    SELECT * FROM jobs 
                    WHERE job_category LIKE ?
                      AND (url_status IS NULL OR url_status NOT IN ('closed', 'expired', '404', 'dead'))
                      AND (status IS NULL OR status NOT IN ('hidden', 'closed', 'expired'))
                    ORDER BY career_priority DESC, created_at DESC LIMIT 20
                """, (pattern,))
            
            if not cursor.description:
                await interaction.response.send_message(f"No {category.name} jobs found.")
                return
                
            columns = [col[0] for col in cursor.description]
            jobs = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        if not jobs:
            await interaction.response.send_message(f"No {category.name} jobs found.")
            return

        cat_emoji = {
            "internship": "🎓", "ai_ml": "🤖", "software": "💻",
            "research": "🔬", "startup": "🚀", "india": "🇮🇳",
            "remote": "🌎", "hardware": "⚡", "new_grad": "🎓"
        }.get(cat, "📋")

        await interaction.response.send_message(f"{cat_emoji} **{category.name} Jobs** — {len(jobs)} found")
        for job in jobs[:5]:
            embed = create_job_embed(job)
            view = JobActionsView(job['id'], job['url'])
            await interaction.followup.send(embed=embed, view=view)
            await interaction.followup.send(embed=embed, view=view)

    @app_commands.command(name="jobs-startups", description="View highly relevant startup jobs")
    @is_authorized()
    async def jobs_startups(self, interaction: discord.Interaction):
        startups = get_startup_jobs()
        if not startups:
            await interaction.response.send_message("No relevant startup jobs found.")
            return
            
        embed = discord.Embed(title="🚀 Startup Opportunities", color=discord.Color.purple())
        for job in startups[:10]:
            title = job['title']
            company = job['company']
            tier = job.get('recommendation_tier', 'Unknown')
            tier_e = TIER_EMOJI.get(tier, '⚪')
            score = job.get('priority_score', job.get('match_score', 0))
            embed.add_field(
                name=f"{tier_e} {title} @ {company}",
                value=f"ID: `{job['id']}` | Priority: {score} | Status: {job['status']}\n[Apply Here]({job['url']})",
                inline=False
            )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="job-view", description="View full AI analysis for a specific job")
    @is_authorized()
    async def job_view(self, interaction: discord.Interaction, job_id: int):
        job = get_job_by_id(job_id)
        if not job:
            await interaction.response.send_message(f"Job ID {job_id} not found.", ephemeral=True)
            return

        embed = create_job_embed(job)
        view = JobActionsView(job['id'], job['url'])
        await interaction.response.send_message(embed=embed, view=view)

    @app_commands.command(name="job-assets", description="Get generated cover letter or assets for a job")
    @is_authorized()
    async def job_assets(self, interaction: discord.Interaction, job_id: int):
        job = get_job_by_id(job_id)
        if not job:
            await interaction.response.send_message(f"Job ID {job_id} not found.", ephemeral=True)
            return
            
        safe_title = "".join(c if c.isalnum() or c.isspace() else "_" for c in job['title']).replace(" ", "_")
        safe_company = "".join(c if c.isalnum() or c.isspace() else "_" for c in job['company']).replace(" ", "_")
        dir_path = f"data/applications/{safe_company}_{safe_title}"
        
        if not os.path.exists(dir_path):
            await interaction.response.send_message(f"No assets found for Job ID {job_id}.", ephemeral=True)
            return
            
        files = []
        for filename in os.listdir(dir_path):
            if filename.endswith(".md") or filename.endswith(".pdf"):
                file_path = os.path.join(dir_path, filename)
                files.append(discord.File(file_path))
                
        if not files:
            await interaction.response.send_message(f"Assets directory exists but is empty for Job ID {job_id}.", ephemeral=True)
            return
            
        await interaction.response.send_message(f"Assets for **{job['title']} @ {job['company']}**:", files=files)

    @app_commands.command(name="job-update", description="Update the status of a job")
    @app_commands.choices(status=[
        app_commands.Choice(name="Saved", value="Saved"),
        app_commands.Choice(name="Applied", value="Applied"),
        app_commands.Choice(name="Rejected", value="Rejected"),
        app_commands.Choice(name="Interview", value="Interview"),
        app_commands.Choice(name="Offer", value="Offer"),
        app_commands.Choice(name="Archive", value="Archive"),
    ])
    @is_authorized()
    async def job_update(self, interaction: discord.Interaction, job_id: int, status: app_commands.Choice[str]):
        success = update_job_status(job_id, status.value)
        if success:
            await interaction.response.send_message(f"✅ Job ID {job_id} marked as **{status.value}**.")
            from app.notifier import notify_action
            await notify_action(f"Job {job_id} marked as **{status.value}** by {interaction.user.name}.")
        else:
            await interaction.response.send_message(f"❌ Failed to update Job ID {job_id}. Not found.", ephemeral=True)

    @app_commands.command(name="jobs-search", description="Search for jobs by title or company")
    @is_authorized()
    async def jobs_search(self, interaction: discord.Interaction, query: str):
        jobs = search_jobs(query)
        if not jobs:
            await interaction.response.send_message(f"No jobs found matching `{query}`.")
            return
            
        embed = discord.Embed(title=f"Search Results: '{query}'", color=discord.Color.teal())
        for job in jobs[:10]:
            title = job['title']
            company = job['company']
            tier = job.get('recommendation_tier', 'Unknown')
            tier_e = TIER_EMOJI.get(tier, '⚪')
            embed.add_field(
                name=f"{tier_e} {title} @ {company}",
                value=f"ID: `{job['id']}` | Tier: {tier} | Status: {job['status']}\n[Link]({job['url']})",
                inline=False
            )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="jobs", description="Quick actionable dashboard of top pending jobs (Pre-AI ranking)")
    @is_authorized()
    async def jobs(self, interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        pending_jobs = get_pending_jobs()
        if not pending_jobs:
            await interaction.followup.send("No pending jobs found in the backlog.")
            return

        for job in pending_jobs:
            job.title = job.title or ""
            job.description = job.description or ""
            job.company = job.company or ""
            job.url = job.url if (job.url and str(job.url).startswith("http")) else "https://example.com/no-url-provided"

        scorer = JobScorer()
        scored_jobs = [scorer.score(job) for job in pending_jobs]
        scored_jobs.sort(key=lambda x: getattr(x, 'career_priority', getattr(x, 'pre_ai_rank', 0)), reverse=True)

        top_jobs = scored_jobs[:100]
        
        summary = f"**Pending Jobs Dashboard**\nTotal pending jobs: {len(pending_jobs)} | Showing top {len(top_jobs)}\n\n"
        
        messages = []
        current_msg = summary
        
        for job in top_jobs:
            exp = getattr(job, 'experience', None)
            exp_str = exp if exp else "Not provided"
            
            signals = []
            if getattr(job, 'fresher_friendly', False): signals.append("Fresher Friendly")
            if "intern" in job.title.lower(): signals.append("Internship")
            signal_str = ", ".join(signals) if signals else "N/A"
            
            # Using job.id safely
            job_str = (
                f"**[{job.id}] {job.title} @ {job.company}**\n"
                f"📍 {job.location or 'Not provided'} | 🏢 {job.source or 'Not provided'}\n"
                f"⭐ Priority: {getattr(job, 'career_priority', 0)} (Pre-AI: {getattr(job, 'pre_ai_rank', 0)}) | 🎓 Exp: {exp_str} | 🚀 Signals: {signal_str}\n"
                f"🔗 [Apply Here]({job.url})\n\n"
            )
            
            if len(current_msg) + len(job_str) > 1900:
                messages.append(current_msg)
                current_msg = job_str
            else:
                current_msg += job_str
                
        if current_msg:
            messages.append(current_msg)
            
        for msg in messages:
            await interaction.followup.send(msg)

    @app_commands.command(name="job", description="View detailed application view for one job")
    @is_authorized()
    async def job_detail(self, interaction: discord.Interaction, job_id: int):
        job = get_job_by_id(job_id)
        if not job:
            await interaction.response.send_message(f"Job ID {job_id} not found.", ephemeral=True)
            return

        from app.models import Job
        job_obj = Job(
            title=job.get('title') or '',
            company=job.get('company') or '',
            location=job.get('location') or '',
            url=job.get('url') or '',
            source=job.get('source') or '',
            description=job.get('description') or ''
        )
        scorer = JobScorer()
        scored_job = scorer.score(job_obj)
        pre_ai_rank = getattr(scored_job, 'pre_ai_rank', 'Unknown')

        job_url = job.get('url')
        job_url = job_url if (job_url and str(job_url).startswith("http")) else "https://example.com/no-url-provided"

        embed = discord.Embed(
            title=f"Job {job['id']}: {job.get('title') or 'Not provided'} @ {job.get('company') or 'Not provided'}",
            url=job_url,
            color=discord.Color.gold()
        )

        embed.add_field(name="Location", value=job.get('location') or "Not provided by source", inline=True)
        embed.add_field(name="Remote/Work Mode", value=job.get('work_mode') or "Not provided by source", inline=True)
        embed.add_field(name="Job Type", value=job.get('employment_type') or "Not provided by source", inline=True)
        
        embed.add_field(name="Source", value=job.get('source') or "Not provided by source", inline=True)
        embed.add_field(name="Experience Req", value=job.get('experience') or "Not provided by source", inline=True)
        embed.add_field(name="Salary/Stipend", value=job.get('salary') or "Not provided by source", inline=True)
        
        embed.add_field(name="Posting Date", value="Not provided by source", inline=True)
        embed.add_field(name="Application Deadline", value="Not provided by source", inline=True)
        embed.add_field(name="Pre-AI Score", value=str(pre_ai_rank), inline=True)
        
        ai_status = job.get('ai_analysis_status', 'pending')
        if ai_status == 'success':
            embed.add_field(name="AI Tier", value=job.get('recommendation_tier', 'Unknown'), inline=True)
            embed.add_field(name="AI Match Score", value=str(job.get('match_score', 0)), inline=True)
            embed.add_field(name="2028 Eligible", value="Yes" if job.get('eligible_2028') else "No", inline=True)
            
            reason = job.get('ai_reason', 'Not provided')
            embed.add_field(name="AI Reasoning", value=reason[:1000] + ("..." if len(reason) > 1000 else ""), inline=False)
            
            missing = job.get('missing_skills')
            if missing and missing != "[]":
                try:
                    missing_list = json.loads(missing)
                    embed.add_field(name="Missing Skills", value=", ".join(missing_list), inline=False)
                except:
                    embed.add_field(name="Missing Skills", value="Parse Error", inline=False)
            else:
                embed.add_field(name="Missing Skills", value="None identified", inline=False)
                
            req = job.get('required_skills')
            if req and req != "[]":
                try:
                    req_list = json.loads(req)
                    embed.add_field(name="Required Skills", value=", ".join(req_list), inline=False)
                except:
                    pass
        else:
            embed.add_field(name="AI Information", value="Not available yet — AI analysis has not been performed.", inline=False)
            
        desc = job.get('description') or ''
        if desc:
            if len(desc) > 950:
                clean_desc = desc[:950] + "... [View Original URL for full description]"
            else:
                clean_desc = desc
            embed.add_field(name="Description Preview", value=clean_desc, inline=False)
        else:
            embed.add_field(name="Description Preview", value="Not provided by source", inline=False)
            
        safe_title = "".join(c if c.isalnum() or c.isspace() else "_" for c in job.get('title', '')).replace(" ", "_")
        safe_company = "".join(c if c.isalnum() or c.isspace() else "_" for c in job.get('company', '')).replace(" ", "_")
        dir_path = f"data/applications/{safe_company}_{safe_title}"
        
        if os.path.exists(dir_path) and any(f.endswith(".md") or f.endswith(".pdf") for f in os.listdir(dir_path)):
            embed.add_field(name="Application Assets", value=f"Generated and available in `{dir_path}/`. Use `/job-assets {job_id}` to retrieve.", inline=False)
        else:
            embed.add_field(name="Application Assets", value="Application assets: Not generated yet", inline=False)
            
        view = JobActionsView(job['id'], job_url)
        await interaction.response.send_message(embed=embed, view=view)

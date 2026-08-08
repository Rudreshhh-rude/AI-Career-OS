import discord
from discord.ext import commands
from discord import app_commands
from app.discord_bot.bot import is_authorized
from app.utils.db_handler import get_recent_passed_jobs, get_job_by_id, update_job_status, search_jobs, get_startup_jobs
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
        else:
            await interaction.response.send_message("❌ Failed to update status.", ephemeral=True)

    @discord.ui.button(label="Reject", style=discord.ButtonStyle.danger)
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        success = update_job_status(self.job_id, "Rejected")
        if success:
            await interaction.response.send_message(f"🗑️ Job {self.job_id} marked as Rejected.", ephemeral=True)
        else:
            await interaction.response.send_message("❌ Failed to update status.", ephemeral=True)

def create_job_embed(job: dict) -> discord.Embed:
    tier = job.get('recommendation_tier', 'Unknown')
    emoji = TIER_EMOJI.get(tier, "⚪")
    color = TIER_COLOR.get(tier, discord.Color.blurple())
    
    embed = discord.Embed(
        title=f"{emoji} {job['title']} @ {job['company']}",
        url=job['url'],
        color=color
    )
    embed.add_field(name="ID", value=str(job['id']), inline=True)
    embed.add_field(name="Tier", value=tier, inline=True)
    embed.add_field(name="Match Score", value=f"{job.get('match_score', 0)}/100", inline=True)
    embed.add_field(name="Priority Score", value=f"{job.get('priority_score', 0)}/100", inline=True)
    embed.add_field(name="2028 Eligible", value="Yes" if job.get('eligible_2028') else "No", inline=True)
    embed.add_field(name="India Eligible", value="🇮🇳 Yes" if job.get('india_eligible') else "No", inline=True)
    
    loc_type = job.get('location_type', 'Unknown')
    work_mode = job.get('work_mode', 'Unknown')
    embed.add_field(name="Location Type", value=loc_type, inline=True)
    embed.add_field(name="Work Mode", value=work_mode, inline=True)
    embed.add_field(name="Category", value=job.get('job_category', 'Unknown'), inline=True)
    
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
    return embed

class JobsCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="jobs-today", description="Show today's AI-analyzed jobs grouped by tier (Strong/Good/Possible)")
    @app_commands.choices(tier=[
        app_commands.Choice(name="All tiers", value="all"),
        app_commands.Choice(name="Strong only", value="Strong"),
        app_commands.Choice(name="Good only", value="Good"),
        app_commands.Choice(name="Possible only", value="Possible"),
    ])
    @is_authorized()
    async def jobs_today(self, interaction: discord.Interaction, tier: app_commands.Choice[str] = None):
        jobs = get_recent_passed_jobs(hours=24)
        if not jobs:
            await interaction.response.send_message("No qualifying jobs found in the last 24 hours.")
            return

        # Filter by tier if specified
        tier_value = tier.value if tier else "all"
        if tier_value != "all":
            jobs = [j for j in jobs if j.get('recommendation_tier') == tier_value]
            if not jobs:
                await interaction.response.send_message(f"No {tier_value} jobs found in the last 24 hours.")
                return

        # Group by tier for display
        strong = [j for j in jobs if j.get('recommendation_tier') == 'Strong']
        good = [j for j in jobs if j.get('recommendation_tier') == 'Good']
        possible = [j for j in jobs if j.get('recommendation_tier') == 'Possible']

        summary = f"**Today's Opportunities** ({len(jobs)} total)\n"
        summary += f"🟢 Strong: {len(strong)} | 🔵 Good: {len(good)} | 🟡 Possible: {len(possible)}\n"
        await interaction.response.send_message(summary)

        # Show top jobs — prioritize by priority_score, then by tier
        top_jobs = (sorted(strong, key=lambda x: x.get('priority_score', 0), reverse=True)[:3] +
                    sorted(good, key=lambda x: x.get('priority_score', 0), reverse=True)[:3] +
                    sorted(possible, key=lambda x: x.get('priority_score', 0), reverse=True)[:2])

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
                    WHERE india_eligible = 1 
                    AND recommendation_tier IN ('Strong', 'Good', 'Possible')
                    ORDER BY priority_score DESC, created_at DESC LIMIT 20
                """)
            elif cat == "remote":
                cursor.execute("""
                    SELECT * FROM jobs 
                    WHERE (location_type LIKE '%Remote%' OR work_mode = 'Remote')
                    AND recommendation_tier IN ('Strong', 'Good', 'Possible')
                    ORDER BY priority_score DESC, created_at DESC LIMIT 20
                """)
            elif cat == "startup":
                cursor.execute("""
                    SELECT * FROM jobs 
                    WHERE recommendation_tier IN ('Strong', 'Good', 'Possible')
                    ORDER BY priority_score DESC, created_at DESC LIMIT 100
                """)
                # Filter startups post-query (is_startup not in DB directly, use source/category)
                columns = [col[0] for col in cursor.description]
                all_jobs = [dict(zip(columns, row)) for row in cursor.fetchall()]
                jobs = [j for j in all_jobs if 'startup' in (j.get('job_category') or '').lower() or 'yc' in (j.get('source') or '').lower()][:20]
                if not jobs:
                    await interaction.response.send_message(f"No startup jobs found.")
                    return
                embed = discord.Embed(title=f"🚀 Startup Jobs", color=discord.Color.purple())
                for job in jobs[:10]:
                    tier_e = TIER_EMOJI.get(job.get('recommendation_tier', ''), '⚪')
                    embed.add_field(
                        name=f"{tier_e} {job['title']} @ {job['company']}",
                        value=f"ID: `{job['id']}` | Match: {job.get('match_score',0)} | [Apply]({job['url']})",
                        inline=False
                    )
                await interaction.response.send_message(embed=embed)
                return
            else:
                # Category-based filter
                cat_map = {
                    "internship": "%intern%",
                    "ai_ml": "%ai%",
                    "software": "%software%",
                    "research": "%research%",
                    "hardware": "%hardware%",
                    "new_grad": "%new_grad%",
                }
                pattern = cat_map.get(cat, f"%{cat}%")
                cursor.execute("""
                    SELECT * FROM jobs 
                    WHERE job_category LIKE ?
                    AND recommendation_tier IN ('Strong', 'Good', 'Possible')
                    ORDER BY priority_score DESC, created_at DESC LIMIT 20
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

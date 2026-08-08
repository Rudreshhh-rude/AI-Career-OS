import discord
from discord.ext import commands
from discord import app_commands
from app.discord_bot.bot import is_authorized
from app.utils.db_handler import add_followup, get_followups, complete_followup, get_job_by_id
from datetime import datetime, timedelta

class FollowupCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="followup-add", description="Add a follow-up reminder for a job")
    @is_authorized()
    async def followup_add(self, interaction: discord.Interaction, job_id: int, days: int, notes: str):
        job = get_job_by_id(job_id)
        if not job:
            await interaction.response.send_message(f"Job ID {job_id} not found.", ephemeral=True)
            return
            
        due_date = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        f_id = add_followup(job_id, notes, due_date)
        
        await interaction.response.send_message(f"Follow-up `{f_id}` added for **{job['title']} @ {job['company']}**.\nDue: {due_date}\nNotes: {notes}")

    @app_commands.command(name="followup-list", description="List all pending follow-ups")
    @is_authorized()
    async def followup_list(self, interaction: discord.Interaction):
        followups = get_followups(pending_only=True)
        if not followups:
            await interaction.response.send_message("No pending follow-ups! 🎉")
            return
            
        embed = discord.Embed(title="Pending Follow-ups", color=discord.Color.orange())
        for f in followups[:10]:
            embed.add_field(
                name=f"Follow-up `#{f['id']}` - Due: {f['due_date'][:10]}",
                value=f"**{f['title']} @ {f['company']}**\nNotes: {f['notes']}\nJob ID: `{f['job_id']}`",
                inline=False
            )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="followup-complete", description="Mark a follow-up as complete")
    @is_authorized()
    async def followup_complete(self, interaction: discord.Interaction, followup_id: int):
        success = complete_followup(followup_id)
        if success:
            await interaction.response.send_message(f" Follow-up `#{followup_id}` marked as completed.")
        else:
            await interaction.response.send_message(f" Follow-up `#{followup_id}` not found.", ephemeral=True)

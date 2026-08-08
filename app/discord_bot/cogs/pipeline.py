import discord
from discord.ext import commands
from discord import app_commands
import asyncio

from app.discord_bot.bot import is_authorized
from app.utils.db_handler import get_pipeline_stats, retry_failed_jobs
from app.config.manager import config

class PipelineCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="pipeline-run", description="Manually trigger the Career OS scraping pipeline")
    @is_authorized()
    async def run_cmd(self, interaction: discord.Interaction):
        await interaction.response.send_message("🚀 Starting pipeline execution in the background... I will update when finished.", ephemeral=False)
        
        loop = asyncio.get_running_loop()
        from app.main import run_pipeline
        def run_pipeline_sync():
            asyncio.run(run_pipeline())
            
        try:
            # Run in executor to prevent blocking Discord
            await loop.run_in_executor(None, run_pipeline_sync)
            await interaction.followup.send("✅ Pipeline execution completed. Check `/jobs-today` for results.")
        except Exception as e:
            await interaction.followup.send(f"❌ Pipeline failed: {e}")

    @app_commands.command(name="pipeline-retry", description="Reset failed AI jobs to pending and re-run the pipeline")
    @is_authorized()
    async def retry_cmd(self, interaction: discord.Interaction):
        count = retry_failed_jobs()
        if count == 0:
            await interaction.response.send_message("ℹ️ No failed jobs to retry. All jobs are either pending, successful, or already applied.")
            return
        await interaction.response.send_message(f"🔄 Reset {count} failed job(s) to pending. Starting pipeline...")

        loop = asyncio.get_running_loop()
        from app.main import run_pipeline
        def run_pipeline_sync():
            asyncio.run(run_pipeline())

        try:
            await loop.run_in_executor(None, run_pipeline_sync)
            await interaction.followup.send(f"✅ Retry pipeline complete. Check `/jobs-today` for results.")
        except Exception as e:
            await interaction.followup.send(f"❌ Retry pipeline failed: {e}")

    @app_commands.command(name="pipeline-stats", description="View database pipeline statistics")
    @is_authorized()
    async def stats_cmd(self, interaction: discord.Interaction):
        stats = get_pipeline_stats()
        
        embed = discord.Embed(title=" Pipeline Statistics", color=discord.Color.blue())
        embed.add_field(name="Total Jobs in DB", value=str(stats['total_jobs_in_db']), inline=False)
        
        status_text = ""
        for status, count in stats['status_breakdown'].items():
            status_text += f"**{status}**: {count}\n"
            
        if not status_text:
            status_text = "No jobs found."
            
        embed.add_field(name="Status Breakdown", value=status_text, inline=False)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="pipeline-providers", description="View AI provider usage statistics")
    @is_authorized()
    async def providers_cmd(self, interaction: discord.Interaction):
        # We don't have dedicated provider usage tracking in DB yet beyond the ai_provider column
        # which is retrieved implicitly. Let's just parse the settings.
        settings_data = config.load("settings.yaml") or {}
        providers = settings_data.get("ai_providers", {})
        
        embed = discord.Embed(title=" AI Providers", color=discord.Color.green())
        for provider_name, details in providers.items():
            model = details.get("model", "unknown")
            is_active = " Active" if details.get("enabled", False) else " Disabled"
            embed.add_field(name=provider_name.capitalize(), value=f"Status: {is_active}\nModel: {model}", inline=False)
            
        await interaction.response.send_message(embed=embed)

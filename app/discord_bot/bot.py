import os
import discord
from discord.ext import commands, tasks
from dotenv import load_dotenv

load_dotenv("config/.env")

TOKEN = os.getenv("DISCORD_BOT_TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID", 0))
ALLOWED_USER_ID = int(os.getenv("ALLOWED_USER_ID", 0))

class CareerOSBot(commands.Bot):
    def __init__(self):
        # We only need slash commands, so we use default intents and explicitly disable message_content
        # to avoid the Privileged message content intent warning.
        intents = discord.Intents.default()
        intents.message_content = False
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        # Load cogs
        from app.discord_bot.cogs.pipeline import PipelineCog
        from app.discord_bot.cogs.jobs import JobsCog
        from app.discord_bot.cogs.followup import FollowupCog
        
        await self.add_cog(PipelineCog(self))
        await self.add_cog(JobsCog(self))
        await self.add_cog(FollowupCog(self))
        
        # Sync slash commands to the specific guild to avoid global sync delay
        if GUILD_ID:
            guild = discord.Object(id=GUILD_ID)
            self.tree.copy_global_to(guild=guild)
            
            # Diagnostic: print loaded commands
            commands_loaded = self.tree.get_commands(guild=guild)
            print(f"Diagnostic: Loaded {len(commands_loaded)} commands before syncing:")
            for cmd in commands_loaded:
                print(f" - /{cmd.name}")
                
            synced = await self.tree.sync(guild=guild)
            print(f"Synced {len(synced)} slash commands to guild {GUILD_ID}")
        else:
            print("WARNING: GUILD_ID is not set in .env! Slash commands will NOT be synced instantly.")
            print("Please add GUILD_ID=<your-server-id> to config/.env")
        
        # Start scheduled background tasks
        self.daily_pipeline.start()

    async def on_ready(self):
        print(f"Logged in as {self.user} (ID: {self.user.id})")
        print("------")

    @tasks.loop(hours=24)
    async def daily_pipeline(self):
        print("Running scheduled daily pipeline...")
        import asyncio
        from app.main import run_pipeline
        
        def run_pipeline_sync():
            from app.utils.db_handler import retry_failed_jobs
            reset_count = retry_failed_jobs()
            print(f"Auto-retrying {reset_count} failed jobs...")
            asyncio.run(run_pipeline())
            
        loop = asyncio.get_running_loop()
        try:
            # Run in a background thread executor so it doesn't block the Discord event loop
            await loop.run_in_executor(None, run_pipeline_sync)
            print("Scheduled pipeline completed successfully.")
        except Exception as e:
            print(f"Scheduled pipeline failed: {e}")
            
            # Optionally report to ALLOWED_USER_ID if valid
            if ALLOWED_USER_ID:
                try:
                    user = await self.fetch_user(ALLOWED_USER_ID)
                    if user:
                        await user.send(f"⚠️ **Pipeline Exception:**\n```\n{e}\n```")
                except Exception as dm_e:
                    print(f"Failed to DM user about failure: {dm_e}")

    @daily_pipeline.before_loop
    async def before_daily_pipeline(self):
        await self.wait_until_ready()

def setup_global_error_handler(bot: commands.Bot):
    import traceback
    @bot.tree.error
    async def on_app_command_error(interaction: discord.Interaction, error: discord.app_commands.AppCommandError):
        print(f"Error executing command /{interaction.command.name if interaction.command else 'unknown'}: {error}")
        traceback.print_exc()
        
        friendly_msg = "❌ An internal error occurred while processing this command. Please check the terminal logs."
        try:
            if interaction.response.is_done():
                await interaction.followup.send(friendly_msg, ephemeral=True)
            else:
                await interaction.response.send_message(friendly_msg, ephemeral=True)
        except Exception as e:
            print(f"Failed to send error message to Discord: {e}")

def is_authorized():
    def predicate(interaction: discord.Interaction) -> bool:
        if ALLOWED_USER_ID == 0:
            return True  # If not configured, allow (or you can block. Better to just pass for testing if missing)
        return interaction.user.id == ALLOWED_USER_ID
    return discord.app_commands.check(predicate)

def start_bot():
    if not TOKEN:
        print("ERROR: DISCORD_BOT_TOKEN not found in .env")
        return
    if not GUILD_ID:
        print("WARNING: GUILD_ID not found in .env. Slash commands require a GUILD_ID for instant registration.")
    if not ALLOWED_USER_ID:
        print("WARNING: ALLOWED_USER_ID not found in .env. Commands will be unprotected!")
        
    bot = CareerOSBot()
    setup_global_error_handler(bot)
    bot.run(TOKEN)

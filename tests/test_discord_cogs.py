import pytest
import discord
from unittest.mock import AsyncMock, patch, MagicMock

@pytest.fixture
def mock_interaction():
    interaction = AsyncMock(spec=discord.Interaction)
    interaction.user = MagicMock()
    interaction.user.id = 123456789
    interaction.response = AsyncMock()
    return interaction

@pytest.mark.asyncio
async def test_job_update_cog(mock_interaction):
    from app.discord_bot.cogs.jobs import JobsCog
    
    cog = JobsCog(bot=MagicMock())
    
    status_choice = MagicMock()
    status_choice.value = "Applied"
    
    with patch("app.discord_bot.cogs.jobs.update_job_status") as mock_update:
        mock_update.return_value = True
        
        await cog.job_update.callback(cog, mock_interaction, 1, status_choice)
        
        mock_update.assert_called_once_with(1, "Applied")
        mock_interaction.response.send_message.assert_called_once()
        assert "Applied" in mock_interaction.response.send_message.call_args[0][0]

@pytest.mark.asyncio
async def test_pipeline_stats_cog(mock_interaction):
    from app.discord_bot.cogs.pipeline import PipelineCog
    
    cog = PipelineCog(bot=MagicMock())
    
    with patch("app.discord_bot.cogs.pipeline.get_pipeline_stats") as mock_stats:
        mock_stats.return_value = {
            "total_jobs_in_db": 100,
            "status_breakdown": {"New": 80, "Applied": 20}
        }
        
        await cog.stats_cmd.callback(cog, mock_interaction)
        
        mock_interaction.response.send_message.assert_called_once()
        embed = mock_interaction.response.send_message.call_args.kwargs['embed']
        
        assert "Pipeline Statistics" in embed.title
        assert len(embed.fields) == 2

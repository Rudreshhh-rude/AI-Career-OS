import pytest
import discord
from unittest.mock import AsyncMock, patch, MagicMock
from app.discord_bot.cogs.jobs import JobsCog
from app.models import Job

@pytest.fixture
def mock_bot():
    bot = MagicMock()
    return bot

@pytest.fixture
def mock_interaction():
    interaction = AsyncMock()
    interaction.response = AsyncMock()
    interaction.followup = AsyncMock()
    interaction.user.name = "TestUser"
    return interaction

@pytest.mark.asyncio
@patch('app.discord_bot.cogs.jobs.get_pending_jobs')
@patch('app.ai.providers.manager.ProviderManager.generate_structured')
@patch('app.ai.providers.manager.ProviderManager.generate')
async def test_jobs_command_with_ai_offline(mock_gen, mock_gen_struct, mock_get_pending, mock_bot, mock_interaction):
    """
    Test that /jobs command successfully returns jobs and NEVER calls AI,
    even if the provider manager is hypothetically called (which it shouldn't be).
    """
    # Force AI to fail if called
    mock_gen.side_effect = ConnectionError("AI IS OFFLINE")
    mock_gen_struct.side_effect = ConnectionError("AI IS OFFLINE")
    
    # Mock database
    j1 = Job(title="SWE Intern", company="Tech A", location="Remote", url="http://techA", source="Unstop", description="a"*500)
    j1.id = 1
    j2 = Job(title="Data Scientist", company="Tech B", location="India", url="http://techB", source="Greenhouse", description="b"*500)
    j2.id = 2
    mock_get_pending.return_value = [j1, j2]
    
    cog = JobsCog(mock_bot)
    
    await cog.jobs.callback(cog, mock_interaction)
    
    # Assert defer was called
    mock_interaction.response.defer.assert_called_once_with(thinking=True)
    
    # Assert followup was called with the summary message
    assert mock_interaction.followup.send.called
    
    # Check that the sent message contains expected job details
    calls = mock_interaction.followup.send.call_args_list
    sent_text = ""
    for call in calls:
        if isinstance(call[0][0], str):
            sent_text += call[0][0]
            
    assert "SWE Intern" in sent_text
    assert "Tech A" in sent_text
    assert "Data Scientist" in sent_text
    assert "http://techA" in sent_text
    
    # Assert AI was NEVER called
    mock_gen.assert_not_called()
    mock_gen_struct.assert_not_called()


@pytest.mark.asyncio
@patch('app.discord_bot.cogs.jobs.get_job_by_id')
@patch('app.ai.providers.manager.ProviderManager.generate_structured')
@patch('app.ai.providers.manager.ProviderManager.generate')
async def test_job_detail_command_no_ai(mock_gen, mock_gen_struct, mock_get_job_by_id, mock_bot, mock_interaction):
    """
    Test that /job <id> returns correct details for an unanalyzed job, 
    displays placeholders, and never calls AI.
    """
    mock_gen.side_effect = ConnectionError("AI IS OFFLINE")
    mock_gen_struct.side_effect = ConnectionError("AI IS OFFLINE")
    
    # Mock unanalyzed job dict
    mock_get_job_by_id.return_value = {
        'id': 99,
        'title': 'AI Engineer',
        'company': 'StartupX',
        'location': 'Bengaluru',
        'url': 'http://apply',
        'source': 'Unstop',
        'description': 'Work on LLMs ' * 100,  # Long description
        'ai_analysis_status': 'pending'
    }
    
    cog = JobsCog(mock_bot)
    
    await cog.job_detail.callback(cog, mock_interaction, 99)
    
    assert mock_interaction.response.send_message.called
    kwargs = mock_interaction.response.send_message.call_args[1]
    
    assert 'embed' in kwargs
    embed = kwargs['embed']
    
    # Verify embed contents
    assert embed.title == "Job 99: AI Engineer @ StartupX"
    
    # Verify AI placeholder is present
    fields = {f.name: f.value for f in embed.fields}
    assert fields['AI Information'] == "Not available yet — AI analysis has not been performed."
    assert fields['Location'] == "Bengaluru"
    assert "..." in fields['Description Preview'] or "View Original URL" in fields['Description Preview']
    
    # AI must not be called
    mock_gen.assert_not_called()
    mock_gen_struct.assert_not_called()


@pytest.mark.asyncio
@patch('app.discord_bot.cogs.jobs.get_pending_jobs')
@patch('app.ai.providers.manager.ProviderManager.generate_structured')
@patch('app.ai.providers.manager.ProviderManager.generate')
async def test_jobs_command_with_null_description_and_url(mock_gen, mock_gen_struct, mock_get_pending, mock_bot, mock_interaction):
    """
    Regression test: Ensure /jobs does not crash when job.description or job.url is None.
    """
    j_null = Job(title=None, company="NoName", location=None, url=None, source="Unstop", description=None)
    j_null.id = 999
    mock_get_pending.return_value = [j_null]
    
    cog = JobsCog(mock_bot)
    await cog.jobs.callback(cog, mock_interaction)
    
    # Assert followup was called successfully
    assert mock_interaction.followup.send.called
    calls = mock_interaction.followup.send.call_args_list
    sent_text = ""
    for call in calls:
        if isinstance(call[0][0], str):
            sent_text += call[0][0]
            
    assert "https://example.com/no-url" in sent_text


@pytest.mark.asyncio
@patch('app.discord_bot.cogs.jobs.get_job_by_id')
async def test_job_detail_command_ai_analyzed(mock_get_job_by_id, mock_bot, mock_interaction):
    """
    Test that /job <id> properly displays AI fields if the job was already analyzed in the past.
    """
    import json
    mock_get_job_by_id.return_value = {
        'id': 100,
        'title': 'Frontend Dev',
        'company': 'BigCorp',
        'location': 'Remote',
        'url': 'http://bigcorp',
        'source': 'Greenhouse',
        'description': 'React developer',
        'ai_analysis_status': 'success',
        'recommendation_tier': 'Strong',
        'match_score': 95,
        'eligible_2028': True,
        'ai_reason': 'Perfect match for frontend.',
        'missing_skills': json.dumps(['AWS']),
        'required_skills': json.dumps(['React', 'TypeScript'])
    }
    
    cog = JobsCog(mock_bot)
    
    await cog.job_detail.callback(cog, mock_interaction, 100)
    
    kwargs = mock_interaction.response.send_message.call_args[1]
    embed = kwargs['embed']
    fields = {f.name: f.value for f in embed.fields}
    
    # Assert AI fields are rendered correctly
    assert fields['AI Tier'] == "Strong"
    assert fields['AI Match Score'] == "95"
    assert fields['2028 Eligible'] == "Yes"
    assert fields['Missing Skills'] == "AWS"
    assert fields['Required Skills'] == "React, TypeScript"
    assert "AI Information" not in fields # Because it was successfully analyzed

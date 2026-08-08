import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
from app.notifier import send_message_to_channel, notify_resume_batch
from app.models import Job

@pytest.mark.asyncio
async def test_send_message_429_handling():
    with patch("aiohttp.ClientSession.post") as mock_post, \
         patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
         
        # Mock responses: First 429 (rate limited), then 200 (success)
        mock_resp_429 = AsyncMock()
        mock_resp_429.status = 429
        mock_resp_429.json.return_value = {"retry_after": 0.5}
        
        mock_resp_200 = AsyncMock()
        mock_resp_200.status = 200
        
        # side_effect with AsyncMock contexts requires a little trick in aiohttp
        ctx_429 = MagicMock()
        ctx_429.__aenter__.return_value = mock_resp_429
        ctx_200 = MagicMock()
        ctx_200.__aenter__.return_value = mock_resp_200
        
        mock_post.side_effect = [ctx_429, ctx_200]
        
        await send_message_to_channel("123", "Hello")
        
        # Verify it retried
        assert mock_post.call_count == 2
        # Verify it slept for the requested retry_after
        mock_sleep.assert_called_once_with(0.5)

@pytest.mark.asyncio
async def test_notify_resume_batch_chunking():
    jobs = []
    for i in range(25):
        j = Job(title=f"Role {i}", company=f"Company {i}", location="Remote", url="http", source="test")
        j.assets = {"placeholder_error": False, "brief": "Content"}
        jobs.append(j)
        
    with patch("app.notifier.send_message_to_channel", new_callable=AsyncMock) as mock_send:
        await notify_resume_batch(jobs)
        
        # Instead of 25 calls, it should batch them.
        # Each job string is ~100-150 chars. 25 jobs * 150 chars = 3750 chars.
        # Should take around 2-3 requests, definitely not 25.
        assert mock_send.call_count < 25
        assert mock_send.call_count >= 1
        
        # Verify no message exceeded 2000 chars
        for call in mock_send.call_args_list:
            args, _ = call
            msg_content = args[1]
            assert len(msg_content) <= 2000

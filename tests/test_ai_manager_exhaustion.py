import pytest
from unittest.mock import patch, AsyncMock
from app.ai.providers.manager import ProviderManager
from pydantic import BaseModel

class DummySchema(BaseModel):
    name: str

@pytest.mark.asyncio
async def test_manager_hard_quota_detection(monkeypatch):
    from app.config.manager import config
    
    def mock_load(filename):
        if filename == "settings.yaml":
            return {"ai": {"primary_provider": "gemini", "fallback_providers": ["groq"], "max_requests_per_provider": 5}}
        return {}
    
    monkeypatch.setattr(config, "load", mock_load)
    
    with patch("app.ai.providers.manager.GeminiProvider") as MockGemini, \
         patch("app.ai.providers.manager.GroqProvider") as MockGroq, \
         patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
         
        mock_gemini_inst = MockGemini.return_value
        mock_groq_inst = MockGroq.return_value
        
        manager = ProviderManager()
        
        # Test 1: Gemini temporary 429 -> retries (not permanently exhausted)
        mock_gemini_inst.generate_structured.side_effect = Exception("429 RESOURCE_EXHAUSTED some normal rate limit")
        mock_groq_inst.generate_structured.return_value = DummySchema(name="groq_success")
        
        result, provider = await manager.generate_structured("prompt", DummySchema)
        assert provider == "groq"
        # Since it wasn't a hard limit, it should have retried 3 times before giving up on Gemini
        assert mock_gemini_inst.generate_structured.call_count == 3
        
        # Reset counters
        mock_gemini_inst.generate_structured.reset_mock()
        manager.usage["gemini"]["rate_limits"] = 0
        
        # Test 2: Gemini explicit daily quota -> permanently exhausted (no retries)
        mock_gemini_inst.generate_structured.side_effect = Exception("429 quota exceeded for metric generativelanguage.googleapis.com/generate_content_free_tier_requests")
        
        result, provider = await manager.generate_structured("prompt", DummySchema)
        assert provider == "groq"
        # Should break immediately, no retries
        assert mock_gemini_inst.generate_structured.call_count == 1
        
        # Reset counters
        mock_gemini_inst.generate_structured.reset_mock()
        mock_groq_inst.generate_structured.reset_mock()
        manager.usage["gemini"]["rate_limits"] = 0
        manager.usage["groq"]["rate_limits"] = 0
        
        # Test 3: Groq explicit TPD exhaustion -> permanently exhausted
        # Make Gemini fail so it falls back to Groq
        mock_gemini_inst.generate_structured.side_effect = Exception("429 RESOURCE_EXHAUSTED Quota Exceeded")
        mock_groq_inst.generate_structured.side_effect = Exception("429 tokens per day limit reached")
        
        with pytest.raises(Exception):
            await manager.generate_structured("prompt", DummySchema)
            
        # Groq should break immediately without retries
        assert mock_groq_inst.generate_structured.call_count == 1

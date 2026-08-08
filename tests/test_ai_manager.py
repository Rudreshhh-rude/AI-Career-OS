import pytest
from unittest.mock import patch, MagicMock
from app.ai.providers.manager import ProviderManager
from app.ai.schema import JobAnalysis
from pydantic import BaseModel

class DummySchema(BaseModel):
    name: str

@pytest.mark.asyncio
async def test_manager_gemini_success(monkeypatch):
    from app.config.manager import config
    
    def mock_load(filename):
        if filename == "settings.yaml":
            return {"ai": {"primary_provider": "gemini", "fallback_providers": ["groq"], "max_requests_per_provider": 5}}
        return {}
    
    monkeypatch.setattr(config, "load", mock_load)
    
    with patch("app.ai.providers.manager.GeminiProvider") as MockGemini, \
         patch("app.ai.providers.manager.GroqProvider") as MockGroq:
         
        mock_gemini_inst = MockGemini.return_value
        mock_gemini_inst.generate_structured.return_value = DummySchema(name="gemini_success")
        
        manager = ProviderManager()
        result, provider = await manager.generate_structured("prompt", DummySchema)
        
        assert provider == "gemini"
        assert result.name == "gemini_success"
        assert manager.usage["gemini"]["requests_made"] == 1
        assert manager.usage["gemini"]["successes"] == 1
        assert manager.usage["groq"]["requests_made"] == 0

@pytest.mark.asyncio
async def test_manager_gemini_fallback_to_groq(monkeypatch):
    from app.config.manager import config
    
    def mock_load(filename):
        if filename == "settings.yaml":
            return {"ai": {"primary_provider": "gemini", "fallback_providers": ["groq"], "max_requests_per_provider": 5}}
        return {}
    
    monkeypatch.setattr(config, "load", mock_load)
    
    with patch("app.ai.providers.manager.GeminiProvider") as MockGemini, \
         patch("app.ai.providers.manager.GroqProvider") as MockGroq:
         
        mock_gemini_inst = MockGemini.return_value
        mock_gemini_inst.generate_structured.side_effect = Exception("429 RESOURCE_EXHAUSTED Quota Exceeded")
        
        mock_groq_inst = MockGroq.return_value
        mock_groq_inst.generate_structured.return_value = DummySchema(name="groq_success")
        
        manager = ProviderManager()
        result, provider = await manager.generate_structured("prompt", DummySchema)
        
        assert provider == "groq"
        assert result.name == "groq_success"
        
        assert manager.usage["gemini"]["requests_made"] >= 1
        assert manager.usage["gemini"]["rate_limits"] >= 1
        
        assert manager.usage["groq"]["requests_made"] == 1
        assert manager.usage["groq"]["successes"] == 1

@pytest.mark.asyncio
async def test_manager_both_exhausted(monkeypatch):
    from app.config.manager import config
    
    def mock_load(filename):
        if filename == "settings.yaml":
            return {"ai": {"primary_provider": "gemini", "fallback_providers": ["groq"], "max_requests_per_provider": 5}}
        return {}
    
    monkeypatch.setattr(config, "load", mock_load)
    
    with patch("app.ai.providers.manager.GeminiProvider") as MockGemini, \
         patch("app.ai.providers.manager.GroqProvider") as MockGroq:
         
        mock_gemini_inst = MockGemini.return_value
        mock_gemini_inst.generate_structured.side_effect = Exception("429 RESOURCE_EXHAUSTED Quota Exceeded")
        
        mock_groq_inst = MockGroq.return_value
        mock_groq_inst.generate_structured.side_effect = Exception("429 Rate limit reached")
        
        manager = ProviderManager()
        
        with pytest.raises(Exception, match="Rate limit reached"):
            await manager.generate_structured("prompt", DummySchema)
            
        assert manager.usage["gemini"]["rate_limits"] >= 1
        assert manager.usage["groq"]["rate_limits"] >= 1

@pytest.mark.asyncio
async def test_manager_max_requests_limit(monkeypatch):
    from app.config.manager import config
    
    def mock_load(filename):
        if filename == "settings.yaml":
            # Note: limit is 1
            return {"ai": {"primary_provider": "gemini", "fallback_providers": ["groq"], "max_requests_per_provider": 1}}
        return {}
    
    monkeypatch.setattr(config, "load", mock_load)
    
    with patch("app.ai.providers.manager.GeminiProvider") as MockGemini, \
         patch("app.ai.providers.manager.GroqProvider") as MockGroq:
         
        mock_gemini_inst = MockGemini.return_value
        mock_gemini_inst.generate_structured.return_value = DummySchema(name="gemini_success")
        
        mock_groq_inst = MockGroq.return_value
        mock_groq_inst.generate_structured.return_value = DummySchema(name="groq_success")
        
        manager = ProviderManager()
        
        # First call works for gemini
        result, provider = await manager.generate_structured("prompt", DummySchema)
        assert provider == "gemini"
        
        # Second call: gemini is at max requests (1), should fallback to groq
        result2, provider2 = await manager.generate_structured("prompt", DummySchema)
        assert provider2 == "groq"
        
        # Third call: both at max requests (1), should fail
        with pytest.raises(Exception, match="No AI providers available"):
            await manager.generate_structured("prompt", DummySchema)

@pytest.mark.asyncio
async def test_analyzer_duplicate_prevention():
    from app.ai.analyzer import JobAnalyzer
    from app.models import Job
    
    job = Job(
        title="Already Analyzed", company="TestCo", location="Remote", url="http", source="Test",
        ai_analysis_status="success", match_score=99
    )
    
    analyzer = JobAnalyzer()
    
    from unittest.mock import AsyncMock
    with patch.object(analyzer.manager, 'generate_structured', new_callable=AsyncMock) as mock_generate:
        analyzed_job = await analyzer.analyze(job)
        
        # Verify it didn't call the provider
        mock_generate.assert_not_called()
        assert analyzed_job.match_score == 99

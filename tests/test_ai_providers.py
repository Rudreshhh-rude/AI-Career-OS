import pytest
import json
from pydantic import BaseModel
from app.ai.providers import get_provider_manager
from app.ai.providers.gemini import GeminiProvider
from unittest.mock import patch, MagicMock

class DummySchema(BaseModel):
    name: str
    score: int

def test_provider_loading(monkeypatch):
    from app.config.manager import config
    
    # Mock settings.yaml
    def mock_load(filename):
        if filename == "settings.yaml":
            return {"ai": {"primary_provider": "gemini", "fallback_providers": []}}
        return {}
        
    monkeypatch.setattr(config, "load", mock_load)
    
    manager = get_provider_manager()
    assert manager.primary_name == "gemini"
    assert "gemini" in manager.providers

def test_provider_loading_unknown(monkeypatch):
    from app.config.manager import config
    
    def mock_load(filename):
        if filename == "settings.yaml":
            return {"ai": {"primary_provider": "unknown_ai"}}
        return {}
        
    monkeypatch.setattr(config, "load", mock_load)
    
    manager = get_provider_manager()
    # It just skips unknown providers, doesn't crash on init
    assert "unknown_ai" not in manager.providers

def test_gemini_successful_structured():
    provider = GeminiProvider()
    
    mock_response = MagicMock()
    mock_response.text = '{"name": "test", "score": 100}'
    
    with patch.object(provider.client.models, 'generate_content', return_value=mock_response):
        result = provider.generate_structured("prompt", DummySchema)
        assert result.name == "test"
        assert result.score == 100

def test_gemini_malformed_response():
    provider = GeminiProvider()
    
    mock_response = MagicMock()
    mock_response.text = '{"name": "test", "score": "not_an_int"}'
    
    with patch.object(provider.client.models, 'generate_content', return_value=mock_response):
        with pytest.raises(Exception):
            provider.generate_structured("prompt", DummySchema)

def test_gemini_api_failure():
    provider = GeminiProvider()
    
    with patch.object(provider.client.models, 'generate_content', side_effect=Exception("Internal Server Error")):
        with pytest.raises(Exception, match="Internal Server Error"):
            provider.generate_structured("prompt", DummySchema)

def test_gemini_rate_limit():
    provider = GeminiProvider()
    
    with patch.object(provider.client.models, 'generate_content', side_effect=Exception("429 RESOURCE_EXHAUSTED Quota exceeded")):
        with pytest.raises(Exception, match="RESOURCE_EXHAUSTED"):
            # Rate limit should immediately raise without waiting full retries
            provider.generate_structured("prompt", DummySchema)

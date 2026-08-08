import time
from typing import Type, Tuple
from pydantic import BaseModel
from app.ai.providers.gemini import GeminiProvider
from app.ai.providers.groq import GroqProvider
from app.config.manager import config

class ProviderManager:
    def __init__(self):
        settings = config.load("settings.yaml") or {}
        ai_config = settings.get("ai", {})
        
        self.primary_name = ai_config.get("primary_provider", "gemini").lower()
        self.fallback_names = [name.lower() for name in ai_config.get("fallback_providers", [])]
        
        models_config = ai_config.get("models", {})
        
        self.providers = {}
        # Initialize providers lazily or here
        self._init_provider(self.primary_name, models_config)
        for name in self.fallback_names:
            self._init_provider(name, models_config)
            
        self.usage = {
            name: {"requests_made": 0, "successes": 0, "rate_limits": 0, "failures": 0}
            for name in [self.primary_name] + self.fallback_names
        }
        
        self.max_requests = ai_config.get("max_requests_per_provider", 30)
        self.last_gemini_request = 0

    def _init_provider(self, name: str, models_config: dict):
        if name not in self.providers:
            model = models_config.get(name)
            if name == "gemini":
                # Currently gemini provider hardcodes the model inside, but we could pass it
                self.providers[name] = GeminiProvider()
            elif name == "groq":
                model_name = model or "llama-3.3-70b-versatile"
                self.providers[name] = GroqProvider(model_name=model_name)

    async def generate_structured(self, prompt: str, schema: Type[BaseModel]) -> Tuple[BaseModel, str]:
        """
        Attempts to generate structured data using primary provider, then fallbacks.
        Returns a tuple of (result: BaseModel, provider_name: str).
        Raises Exception if all providers fail.
        """
        import asyncio
        providers_to_try = [self.primary_name] + self.fallback_names
        
        last_exception = None
        
        for provider_name in providers_to_try:
            if provider_name not in self.providers:
                continue
                
            usage = self.usage[provider_name]
            
            if usage["requests_made"] >= self.max_requests:
                continue
                
            if usage["rate_limits"] > 0:
                continue
                
            provider = self.providers[provider_name]
            
            if provider_name == "gemini":
                now = time.time()
                elapsed = now - self.last_gemini_request
                if elapsed < 4.0:
                    await asyncio.sleep(4.0 - elapsed)
                self.last_gemini_request = time.time()
            
            retries = 3
            for attempt in range(retries):
                try:
                    usage["requests_made"] += 1
                    result = await asyncio.to_thread(provider.generate_structured, prompt, schema)
                    usage["successes"] += 1
                    return result, provider_name
                    
                except Exception as e:
                    error_str = str(e).lower()
                    last_exception = e
                    
                    if "429" in error_str or "quota" in error_str or "resource_exhausted" in error_str or "rate limit" in error_str:
                        # Hard quota exhaustion check
                        if "tokens per day" in error_str or "tpd" in error_str or "daily limit" in error_str or "quota exceeded for metric" in error_str:
                            usage["rate_limits"] += 1
                            break # Do not retry on hard limits
                            
                        if attempt < retries - 1:
                            await asyncio.sleep(2 ** attempt)  # Exponential backoff
                            continue
                        usage["rate_limits"] += 1
                    else:
                        usage["failures"] += 1
                    
                    # Break out of retry loop for this provider on non-429 or exhausted retries
                    break
                    
        if last_exception:
            raise last_exception
        else:
            raise Exception("No AI providers available or all hit max requests.")

    async def generate(self, prompt: str) -> Tuple[str, str]:
        """
        Attempts to generate unstructured text data using primary provider, then fallbacks.
        Returns a tuple of (result: str, provider_name: str).
        """
        import asyncio
        providers_to_try = [self.primary_name] + self.fallback_names
        last_exception = None
        
        for provider_name in providers_to_try:
            if provider_name not in self.providers:
                continue
                
            usage = self.usage[provider_name]
            if usage["requests_made"] >= self.max_requests:
                continue
            if usage["rate_limits"] > 0:
                continue
                
            provider = self.providers[provider_name]
            
            if provider_name == "gemini":
                now = time.time()
                elapsed = now - self.last_gemini_request
                if elapsed < 4.0:
                    await asyncio.sleep(4.0 - elapsed)
                self.last_gemini_request = time.time()
            
            retries = 3
            for attempt in range(retries):
                try:
                    usage["requests_made"] += 1
                    result = await asyncio.to_thread(provider.generate, prompt)
                    usage["successes"] += 1
                    return result, provider_name
                except Exception as e:
                    error_str = str(e).lower()
                    last_exception = e
                    if "429" in error_str or "quota" in error_str or "resource_exhausted" in error_str or "rate limit" in error_str:
                        # Hard quota exhaustion check
                        if "tokens per day" in error_str or "tpd" in error_str or "daily limit" in error_str or "quota exceeded for metric" in error_str:
                            usage["rate_limits"] += 1
                            break # Do not retry on hard limits
                            
                        if attempt < retries - 1:
                            await asyncio.sleep(2 ** attempt)
                            continue
                        usage["rate_limits"] += 1
                    else:
                        usage["failures"] += 1
                    break
                
        if last_exception:
            raise last_exception
        else:
            raise Exception("No AI providers available or all hit max requests.")

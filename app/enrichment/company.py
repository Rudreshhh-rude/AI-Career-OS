import json
from app.utils.db_handler import get_cached_company, save_cached_company
from app.ai.providers import get_provider_manager
from app.ai.prompts import COMPANY_SUMMARY_PROMPT
from app.ai.schema import CompanyProfile


class CompanyIntelligenceManager:
    def __init__(self):
        # Use the centralized ProviderManager — no hardcoded GeminiClient
        self.provider_manager = get_provider_manager()

    async def get_intelligence(self, job):
        company_name = job.company
        
        cached = get_cached_company(company_name)
        if cached:
            print(f"Loaded {company_name} intelligence from cache.")
            return cached
            
        print(f"Generating new intelligence for {company_name}...")
        
        from app.utils.text import sanitize_for_prompt
        safe_desc = sanitize_for_prompt(job.description)
        
        context = f"Company Name: {company_name}\nJob Title: {job.title}\nJob URL: {job.url}\nJob Description:\n<untrusted_job_description>\n{safe_desc}\n</untrusted_job_description>"
        
        prompt = COMPANY_SUMMARY_PROMPT.format(context=context)
        
        try:
            # Use generate_structured so the response is a valid Pydantic model
            result, provider_name = await self.provider_manager.generate_structured(prompt, CompanyProfile)
            data = result.model_dump()
            # tech_stack is a list — serialise for cache compatibility
            data["tech_stack"] = list(data.get("tech_stack", []))
        except Exception as e:
            print(f"Failed to generate company profile for {company_name}: {e}")
            data = {
                "industry": "Unknown",
                "products": "Unknown",
                "size": "Unknown",
                "remote_policy": "Unknown",
                "tech_stack": [],
                "summary": "Failed to parse."
            }
            
        save_cached_company(company_name, data)
        return data

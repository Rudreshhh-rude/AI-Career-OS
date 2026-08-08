import pytest
import re
from app.sources.yc import YCSource
from app.models import Job

def extract_company_from_yc_title(title):
    match = re.match(r"^(.*?)(?:\s+\(YC|\s+is hiring|\s+hiring)", title, re.IGNORECASE)
    return match.group(1).strip() if match else "YC Startup"

def test_yc_company_extraction():
    assert extract_company_from_yc_title("Cursor (YC S21) is hiring a software engineer") == "Cursor"
    assert extract_company_from_yc_title("Perplexity (YC W19) is hiring") == "Perplexity"
    assert extract_company_from_yc_title("Unusual-Name.ai is hiring developers") == "Unusual-Name.ai"
    assert extract_company_from_yc_title("Stripe hiring engineers") == "Stripe"
    assert extract_company_from_yc_title("Just a random title without patterns") == "YC Startup"

def test_startups_yaml_parsing(monkeypatch):
    import yaml
    from app.config.manager import ConfigManager
    
    manager = ConfigManager()
    
    # We expect startups.yaml to be successfully parsed and loaded
    startups = manager.load("startups.yaml")
    
    assert "startups" in startups
    companies = [s["company"] for s in startups["startups"]]
    assert "Cursor" in companies
    assert "Perplexity" in companies

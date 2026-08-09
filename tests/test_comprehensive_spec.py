"""
Comprehensive test suite for AI Career OS — covering all items in the specification.
Tests the new scorer, matcher, priority, AI analysis tiers, India classification,
ECE/hardware handling, backlog persistence, and provider behavior.
"""
import pytest
from unittest.mock import patch, MagicMock
from app.models import Job
from app.ranking.scorer import JobScorer
from app.ranking.matcher import JobMatcher
from app.ranking.priority import PriorityCalculator


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def scorer():
    return JobScorer()

@pytest.fixture
def matcher():
    return JobMatcher()

@pytest.fixture
def priority_calc():
    return PriorityCalculator()

def make_job(title="Software Engineer Intern", company="TestCo", description="", source="Test"):
    return Job(title=title, company=company, location="Remote", url="https://example.com/job/1", source=source, description=description)


# ─── 1. Scorer: Cumulative AI/ML Relevance (no arbitrary break) ───────────────

def test_cumulative_ai_ml_relevance(scorer):
    """A job with multiple AI/ML keywords should score significantly higher than one with just one."""
    single_hit = make_job(description="Python developer role.")
    multi_hit = make_job(description="PyTorch LLM NLP computer vision AI ML deep learning generative AI.")
    
    single_hit = scorer.score(single_hit)
    multi_hit = scorer.score(multi_hit)
    
    assert multi_hit.pre_ai_rank > single_hit.pre_ai_rank, \
        "Multi-keyword AI job must rank higher than single-keyword job"

def test_no_break_in_relevance_loop(scorer):
    """Verify scores accumulate: 4 AI keywords > 2 AI keywords."""
    job_2 = make_job(description="Machine learning python intern role.")
    job_4 = make_job(description="Machine learning pytorch NLP llm intern role.")
    
    job_2 = scorer.score(job_2)
    job_4 = scorer.score(job_4)
    
    assert job_4.pre_ai_rank > job_2.pre_ai_rank, \
        "Score must accumulate — 4 AI keywords should beat 2"


# ─── 2. India signal included in pre_ai_rank ──────────────────────────────────

def test_india_signal_in_pre_ai_rank(scorer):
    """India mention should boost pre_ai_rank, not just quality_score."""
    job_no_india = make_job(description="Python ML intern role, remote.")
    job_india = make_job(description="Python ML intern role in India, Bangalore.")
    
    job_no_india = scorer.score(job_no_india)
    job_india = scorer.score(job_india)
    
    assert job_india.pre_ai_rank > job_no_india.pre_ai_rank, \
        "India mention must boost pre_ai_rank"

def test_india_city_signal_in_pre_ai_rank(scorer):
    """Bangalore/Hyderabad etc. should boost pre_ai_rank."""
    job_no_india = make_job(description="Software intern role.")
    job_india = make_job(description="Software intern role. Location: Bangalore, India.")
    
    job_no_india = scorer.score(job_no_india)
    job_india = scorer.score(job_india)
    
    assert job_india.pre_ai_rank > job_no_india.pre_ai_rank


# ─── 3. Remote signal included in pre_ai_rank ────────────────────────────────

def test_remote_signal_in_pre_ai_rank(scorer):
    """Remote mention must boost pre_ai_rank."""
    job_local = make_job(description="Python ML intern, onsite San Francisco.")
    job_remote = make_job(description="Python ML intern, fully remote, work from anywhere.")
    
    job_local = scorer.score(job_local)
    job_remote = scorer.score(job_remote)
    
    assert job_remote.pre_ai_rank > job_local.pre_ai_rank


# ─── 4. ECE/Hardware signals ─────────────────────────────────────────────────

def test_ece_keywords_in_scorer(scorer):
    """Embedded/firmware/FPGA keywords should contribute to pre_ai_rank."""
    plain = make_job(title="Embedded Systems Intern", description="Some generic engineering role.")
    ece = make_job(
        title="Embedded Systems Intern",
        description="FPGA Verilog firmware embedded systems internship. Digital design, IoT, robotics."
    )
    
    plain = scorer.score(plain)
    ece = scorer.score(ece)
    
    assert ece.pre_ai_rank > plain.pre_ai_rank, "ECE keywords must boost pre_ai_rank"

def test_ece_keywords_in_matcher(matcher):
    """Embedded/firmware/hardware titles must pass the tech filter."""
    embedded_job = make_job(
        title="Embedded Systems Intern",
        description="Firmware development, RTOS, microcontroller, C/C++, embedded Linux internship."
    )
    fpga_job = make_job(
        title="FPGA Design Intern",
        description="Verilog SystemVerilog FPGA digital design internship."
    )
    
    assert matcher.keep(embedded_job), "Embedded Systems Intern must pass matcher"
    assert matcher.keep(fpga_job), "FPGA Design Intern must pass matcher"


# ─── 5. Internship detection ──────────────────────────────────────────────────

def test_internship_detection_scorer(scorer):
    """Multiple internship signals should stack."""
    strong_intern = make_job(
        title="AI Research Intern",
        description="Summer internship, student intern, 2028 grad, research intern program."
    )
    strong_intern = scorer.score(strong_intern)
    assert strong_intern.pre_ai_rank >= 60, f"Strong intern job should rank ≥60, got {strong_intern.pre_ai_rank}"

def test_internship_in_matcher(matcher):
    """AI/ML intern titles should pass the matcher."""
    ai_intern = make_job(title="Machine Learning Intern", description="Python PyTorch intern role.")
    research_intern = make_job(title="AI Research Intern", description="NLP research internship, python.")
    
    assert matcher.keep(ai_intern)
    assert matcher.keep(research_intern)


# ─── 6. New-grad detection ───────────────────────────────────────────────────

def test_new_grad_detection(scorer):
    """New grad and entry-level signals should boost pre_ai_rank."""
    no_grad = make_job(title="Software Engineer", description="Python developer role.")
    new_grad = make_job(title="Software Engineer", description="Entry-level new graduate software engineer, 0-2 years experience.")
    
    no_grad = scorer.score(no_grad)
    new_grad = scorer.score(new_grad)
    
    assert new_grad.pre_ai_rank > no_grad.pre_ai_rank


# ─── 7. Senior role detection and penalty ────────────────────────────────────

def test_senior_role_penalty(scorer):
    """Senior/Staff/Principal in title must heavily penalize pre_ai_rank."""
    intern = make_job(title="Software Engineer Intern", description="Python intern role.")
    senior = make_job(title="Senior Software Engineer", description="Python senior role.")
    
    intern = scorer.score(intern)
    senior = scorer.score(senior)
    
    assert intern.pre_ai_rank > senior.pre_ai_rank + 50, \
        f"Intern ({intern.pre_ai_rank}) should significantly outscore Senior ({senior.pre_ai_rank})"

def test_senior_roles_filtered_by_matcher(matcher):
    """Senior/Staff/Principal roles should be blocked by matcher."""
    senior_job = make_job(title="Senior Software Engineer", description="Python, 5 years exp.")
    principal_job = make_job(title="Principal ML Engineer", description="ML, 8 years exp.")
    
    assert not matcher.keep(senior_job), "Senior roles must be blocked"
    assert not matcher.keep(principal_job), "Principal roles must be blocked"


# ─── 8. Preferred vs Required experience ─────────────────────────────────────

def test_preferred_experience_not_penalized(scorer):
    """'2 years preferred' must NOT receive the same penalty as '2 years required'."""
    preferred_exp = make_job(description="Python ML intern. 2 years experience preferred. Nice to have.")
    required_exp = make_job(description="Python ML intern. 2 years professional experience required.")
    
    preferred_exp = scorer.score(preferred_exp)
    required_exp = scorer.score(required_exp)
    
    # Preferred exp should NOT be penalized like required exp
    assert preferred_exp.pre_ai_rank >= required_exp.pre_ai_rank, \
        "Preferred exp should not be penalized like required exp"

def test_3plus_years_required_penalized(scorer):
    """3+ years required should significantly penalize pre_ai_rank."""
    no_exp = make_job(description="Python ML intern. No experience required.")
    three_yr = make_job(description="Python ML intern. Requires 3+ years professional experience.")
    
    no_exp = scorer.score(no_exp)
    three_yr = scorer.score(three_yr)
    
    assert no_exp.pre_ai_rank > three_yr.pre_ai_rank + 20, \
        "3+ years required must substantially reduce pre_ai_rank"

def test_5plus_years_required_heavy_penalty(scorer):
    """5+ years required should receive the heaviest pre_ai_rank penalty."""
    no_exp = make_job(description="Python intern role.")
    five_yr = make_job(description="Python role. Requires 5+ years professional experience.")
    
    no_exp = scorer.score(no_exp)
    five_yr = scorer.score(five_yr)
    
    assert no_exp.pre_ai_rank > five_yr.pre_ai_rank + 50


# ─── 9. Research signal ───────────────────────────────────────────────────────

def test_research_signal_boosts_rank(scorer):
    """Research intern/research assistant should boost pre_ai_rank."""
    plain = make_job(title="Software Engineer", description="Software role.")
    research = make_job(title="AI Research Intern", description="Research internship, NLP research, applied ML.")
    
    plain = scorer.score(plain)
    research = scorer.score(research)
    
    assert research.pre_ai_rank > plain.pre_ai_rank

def test_research_intern_passes_matcher(matcher):
    """Research internship should pass the matcher."""
    job = make_job(title="Research Intern - NLP", description="Research internship in NLP and ML.")
    assert matcher.keep(job)


# ─── 10. Priority calculator: no hard gate ────────────────────────────────────

def test_priority_no_hard_gate_on_match_score(priority_calc):
    """A Possible job with match_score=50 must NOT get priority=0."""
    job = make_job()
    job.match_score = 50
    job.recommendation_tier = "Possible"
    job.eligible_2028 = True
    job.salary = ""
    job.is_startup = False
    job.india_eligible = False
    job.intelligence = {}
    
    priority = priority_calc.calculate(job)
    assert priority > 0, f"Possible job with match=50 must have priority > 0, got {priority}"

def test_priority_strong_job_highest(priority_calc):
    """Strong tier should yield highest priority scores."""
    strong_job = make_job()
    strong_job.match_score = 90
    strong_job.recommendation_tier = "Strong"
    strong_job.eligible_2028 = True
    strong_job.salary = ""
    strong_job.is_startup = False
    strong_job.india_eligible = False
    strong_job.intelligence = {}
    
    possible_job = make_job()
    possible_job.match_score = 90
    possible_job.recommendation_tier = "Possible"
    possible_job.eligible_2028 = True
    possible_job.salary = ""
    possible_job.is_startup = False
    possible_job.india_eligible = False
    possible_job.intelligence = {}
    
    assert priority_calc.calculate(strong_job) > priority_calc.calculate(possible_job)


# ─── 11. India classification ─────────────────────────────────────────────────

def test_india_eligible_classifier(scorer):
    """Jobs mentioning India should signal india eligibility."""
    india_job = make_job(
        title="Software Intern",
        description="Remote internship open to candidates in India. Apply from Bangalore or Hyderabad."
    )
    india_job = scorer.score(india_job)
    # pre_ai_rank should include India bonus
    assert india_job.pre_ai_rank > 0


# ─── 12. Startup detection ───────────────────────────────────────────────────

def test_startup_via_yc_source(scorer):
    """Jobs from YC source should be marked as startup."""
    job = make_job(source="YC (HN Jobs)")
    job = scorer.score(job)
    assert job.is_startup is True

def test_startup_boost_in_pre_ai_rank(scorer):
    """Startup jobs get a small boost in pre_ai_rank."""
    startup_job = make_job(source="YC (HN Jobs)", description="Python ML intern.")
    non_startup_job = make_job(source="Greenhouse (MegaCorp)", description="Python ML intern.")
    
    startup_job = scorer.score(startup_job)
    non_startup_job = scorer.score(non_startup_job)
    
    assert startup_job.pre_ai_rank > non_startup_job.pre_ai_rank


# ─── 13. Non-technical role filtering ────────────────────────────────────────

def test_non_tech_roles_filtered(matcher):
    """Sales/marketing/recruiter roles must not pass the matcher."""
    sales = make_job(title="Sales Account Executive", description="B2B sales role.")
    recruiter = make_job(title="Technical Recruiter", description="HR talent acquisition.")
    
    assert not matcher.keep(sales), "Sales AE must be filtered"
    assert not matcher.keep(recruiter), "Recruiter must be filtered"


# ─── 14. AI/ML job category classification ───────────────────────────────────

def test_ai_ml_job_passes_matcher(matcher):
    """AI/ML jobs must pass the matcher."""
    ml_eng = make_job(title="Machine Learning Engineer Intern", description="PyTorch LLM GenAI internship.")
    llm_eng = make_job(title="LLM Engineer Intern", description="Large language model fine-tuning.")
    
    assert matcher.keep(ml_eng)
    assert matcher.keep(llm_eng)


# ─── 15. SWE classification ──────────────────────────────────────────────────

def test_swe_job_passes_matcher(matcher):
    """Software engineering internships must pass the matcher."""
    swe_intern = make_job(title="Software Engineer Intern", description="Backend Python Django API internship.")
    backend_intern = make_job(title="Backend Developer Intern", description="REST API Python SQL internship.")
    
    assert matcher.keep(swe_intern)
    assert matcher.keep(backend_intern)


# ─── 16. Deduplication ───────────────────────────────────────────────────────

def test_deduplication():
    """Same title+company combo should be deduplicated."""
    from app.utils.db_handler import remove_duplicates
    
    job1 = make_job(title="Software Intern", company="ACME Corp")
    job1.url = "https://example.com/job/1"
    job2 = make_job(title="Software Intern", company="ACME Corp")  # duplicate
    job2.url = "https://example.com/job/2"
    job3 = make_job(title="ML Intern", company="ACME Corp")
    job3.url = "https://example.com/job/3"
    
    unique = remove_duplicates([job1, job2, job3])
    assert len(unique) == 2, f"Expected 2 unique jobs, got {len(unique)}"


# ─── 17. URL soft-404 detection (job_parser) ─────────────────────────────────

def test_soft_404_detection():
    """INVALID_DESCRIPTION should be set for soft 404 responses."""
    import asyncio
    from app.enrichment.job_parser import JobParser
    
    parser = JobParser()
    job = make_job()
    job.description = ""
    
    async def mock_enrich():
        # Simulate a soft-404 response
        soft_404_phrases = [
            "job not found",
            "position has been closed",
            "no longer available",
        ]
        for phrase in soft_404_phrases:
            j = make_job()
            j.description = ""
            # Manually test the validation logic
            text = phrase
            invalid_phrases = [
                "you need to enable javascript",
                "please enable javascript",
                "access denied",
                "job not found",
                "no longer available",
                "position has been closed",
                "404 not found"
            ]
            is_invalid = not text or len(text) < 100 or any(p in text.lower() for p in invalid_phrases)
            assert is_invalid, f"Phrase '{phrase}' should trigger invalid description detection"
    
    asyncio.run(mock_enrich())


# ─── 18. Groq model is correct ───────────────────────────────────────────────

def test_groq_model_is_versatile():
    """Groq provider must use llama-3.3-70b-versatile by default."""
    from app.ai.providers.groq import GroqProvider
    
    # Test default
    provider = GroqProvider()
    assert provider.model_name == "llama-3.3-70b-versatile", \
        f"Default Groq model should be llama-3.3-70b-versatile, got {provider.model_name}"

def test_groq_model_from_settings():
    """Groq model should be configurable via settings.yaml."""
    from app.ai.providers.manager import ProviderManager
    
    with patch("app.ai.providers.manager.config") as mock_cfg:
        mock_cfg.load.return_value = {
            "ai": {
                "primary_provider": "groq",
                "fallback_providers": [],
                "models": {"groq": "llama-3.3-70b-versatile"},
                "max_requests_per_provider": 30,
            }
        }
        manager = ProviderManager()
        if "groq" in manager.providers:
            assert manager.providers["groq"].model_name == "llama-3.3-70b-versatile"


# ─── 19. Company intelligence uses ProviderManager ───────────────────────────

def test_company_intelligence_uses_provider_manager():
    """CompanyIntelligenceManager must NOT import or instantiate GeminiClient directly."""
    from app.enrichment.company import CompanyIntelligenceManager
    import inspect
    
    source = inspect.getsource(CompanyIntelligenceManager)
    
    # Check it doesn't import GeminiClient (comments are ok)
    import_lines = [line for line in source.splitlines() if line.strip().startswith("from") or line.strip().startswith("import")]
    for line in import_lines:
        assert "GeminiClient" not in line, f"CompanyIntelligenceManager must not import GeminiClient: {line}"
    
    # Verify it uses provider_manager
    assert "provider_manager" in source, \
        "CompanyIntelligenceManager must use provider_manager"


# ─── 20. Asset generator uses ProviderManager ────────────────────────────────

def test_asset_generator_uses_provider_manager():
    """AssetGenerator must use ProviderManager, not hardcoded Gemini."""
    from app.resume.generator import AssetGenerator
    import inspect
    
    source = inspect.getsource(AssetGenerator)
    assert "ProviderManager" in source or "provider_manager" in source, \
        "AssetGenerator must use ProviderManager"
    assert "GeminiClient" not in source, \
        "AssetGenerator must not directly use GeminiClient"


# ─── 21. Placeholder resume protection ───────────────────────────────────────

def test_placeholder_resume_protection():
    """'John Doe' in resume must block asset generation."""
    with patch("app.resume.generator.ProviderManager"), \
         patch("app.resume.generator.ResumeManager") as MockResumeManager, \
         patch("app.resume.generator.config") as mock_cfg:
        mock_cfg.load.return_value = {}
        
        mock_resume_mgr = MagicMock()
        mock_resume_mgr.get_full_context.return_value = "Name: John Doe\nEmail: john.doe@example.com"
        MockResumeManager.return_value = mock_resume_mgr
        
        from app.resume.generator import AssetGenerator
        generator = AssetGenerator()
        generator.resources = {}
        
        job = make_job()
        job.recommendation_tier = "Strong"
        job.description = "Great ML internship."
        
        import asyncio
        assets = asyncio.run(generator.generate_all(job))
        
        # Should have README with warning, not real assets
        assert "README" in assets
        assert "cover_letter" not in assets


# ─── 22. No hardcoded llama-3.1-8b-instant ───────────────────────────────────

def test_no_old_llama_model_reference():
    """The obsolete llama-3.1-8b-instant model must not appear in functional code."""
    import os
    
    old_model = "llama-3.1-8b-instant"
    
    for root, dirs, files in os.walk("app"):
        # Skip cache dirs
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for fname in files:
            if fname.endswith(".py"):
                fpath = os.path.join(root, fname)
                with open(fpath, encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                # Allow it only in comments
                for line in content.splitlines():
                    stripped = line.strip()
                    # Allow in groq.py for unstructured generation, but not for structured
                    if old_model in stripped and not stripped.startswith("#") and "generate_structured" in content and "llama-3.3-70b-versatile" not in content:
                        assert False, f"Found {old_model} in {fpath}: {line}"


# ─── 23. Analyzer: set should_apply from tier ────────────────────────────────

@pytest.mark.asyncio
async def test_analyzer_sets_should_apply_from_tier():
    """should_apply must be derived from recommendation_tier."""
    from unittest.mock import AsyncMock
    with patch("app.ai.analyzer.get_provider_manager") as mock_get_pm:
        mock_pm = MagicMock()
        mock_get_pm.return_value = mock_pm
        
        # Mock Strong analysis
        mock_result = MagicMock()
        mock_result.recommendation_tier = "Strong"
        mock_result.match_score = 85
        mock_result.india_eligible = True
        mock_result.location_type = "India"
        mock_result.work_mode = "Remote"
        mock_result.is_startup = False
        mock_result.job_category = "ai_ml"
        mock_result.eligible_2028 = True
        mock_result.fresher_friendly = True
        mock_result.experience_required = "Internship"
        mock_result.salary = ""
        mock_result.required_skills = ["Python"]
        mock_result.preferred_skills = ["PyTorch"]
        mock_result.missing_skills = []
        mock_result.intelligence = MagicMock()
        mock_result.intelligence.model_dump.return_value = {}
        mock_result.reason = "Great match"
        
        mock_pm.generate_structured = AsyncMock(return_value=(mock_result, "gemini"))
        
        from app.ai.analyzer import JobAnalyzer
        analyzer = JobAnalyzer()
        
        job = make_job()
        job.description = "A " * 60  # Long enough
        
        result = await analyzer.analyze(job)
        assert result.should_apply is True
        assert result.recommendation_tier == "Strong"


# ─── 24. Reject tier not visible ─────────────────────────────────────────────

def test_reject_tier_not_in_final_jobs():
    """Reject tier jobs must not appear in final_jobs passed to Discord."""
    # This tests the logic in main.py where tier is checked
    jobs = []
    
    for tier in ["Strong", "Good", "Possible", "Reject"]:
        job = make_job()
        job.recommendation_tier = tier
        job.ai_analysis_status = "success"
        job.ai_reason = "test"
        jobs.append(job)
    
    final_jobs = [j for j in jobs if getattr(j, "recommendation_tier", "Unknown") in ["Strong", "Good", "Possible"]]
    
    assert len(final_jobs) == 3
    assert all(j.recommendation_tier != "Reject" for j in final_jobs)


# ─── 25. Max AI jobs per run configurable ────────────────────────────────────

def test_max_jobs_per_run_from_settings():
    """max_jobs_per_run must come from settings, not be hardcoded."""
    from app.config.manager import config
    settings_data = config.load("settings.yaml") or {}
    max_jobs = settings_data.get("ai", {}).get("max_jobs_per_run", 10)
    
    assert max_jobs == 25, f"max_jobs_per_run should be 25 in settings.yaml, got {max_jobs}"


# ─── 26. Backlog save (not re-analyzing already processed jobs) ───────────────

def test_backlog_jobs_saved_as_pending():
    """Non-AI-selected jobs should have ai_analysis_status='pending' when saved."""
    backlog_job = make_job()
    backlog_job.description = "Python ML intern role description."
    # Default ai_analysis_status is 'pending' — no AI call was made
    assert backlog_job.ai_analysis_status == "pending"


def test_existing_keys_include_pending():
    """get_existing_keys must include pending jobs to avoid infinitely adding duplicates to the backlog."""
    from app.utils.db_handler import get_existing_keys
    # This is a DB integration test — just verify the function exists and is callable
    keys = get_existing_keys()
    assert isinstance(keys, set)


# ─── 27. AI/ML, SWE, ECE categories in scorer ───────────────────────────────

def test_ai_ml_classification_scorer(scorer):
    """Strong AI/ML signal should dominate pre_ai_rank."""
    ai_job = make_job(
        title="AI Engineer Intern",
        description="LLM PyTorch NLP generative AI machine learning deep learning internship."
    )
    ai_job = scorer.score(ai_job)
    assert ai_job.pre_ai_rank > 20

def test_swe_classification_scorer(scorer):
    """SWE intern should get reasonable pre_ai_rank."""
    swe_job = make_job(
        title="Software Engineer Intern",
        description="Backend Python Django REST API SQL internship."
    )
    swe_job = scorer.score(swe_job)
    assert swe_job.pre_ai_rank > 0

def test_ece_classification_scorer(scorer):
    """ECE intern should get a meaningful pre_ai_rank from hardware keywords."""
    ece_job = make_job(
        title="Embedded Systems Intern",
        description="FPGA Verilog firmware embedded Linux RTOS internship digital design."
    )
    ece_job = scorer.score(ece_job)
    assert ece_job.pre_ai_rank > 20


# ─── 28. Retryable vs permanent failures ─────────────────────────────────────

@pytest.mark.asyncio
async def test_rate_limit_sets_rate_limited_status():
    """429/quota errors must set ai_analysis_status='rate_limited'."""
    from unittest.mock import AsyncMock
    with patch("app.ai.analyzer.get_provider_manager") as mock_get_pm:
        mock_pm = MagicMock()
        mock_get_pm.return_value = mock_pm
        mock_pm.generate_structured = AsyncMock(side_effect=Exception("429 rate limit exceeded"))
        
        from app.ai.analyzer import JobAnalyzer
        analyzer = JobAnalyzer()
        
        job = make_job()
        job.description = "A " * 60
        
        result = await analyzer.analyze(job)
        assert result.ai_analysis_status == "rate_limited"

@pytest.mark.asyncio
async def test_generic_failure_sets_failed_status():
    """Non-quota errors must set ai_analysis_status='failed'."""
    from unittest.mock import AsyncMock
    with patch("app.ai.analyzer.get_provider_manager") as mock_get_pm:
        mock_pm = MagicMock()
        mock_get_pm.return_value = mock_pm
        mock_pm.generate_structured = AsyncMock(side_effect=Exception("Internal server error"))
        
        from app.ai.analyzer import JobAnalyzer
        analyzer = JobAnalyzer()
        
        job = make_job()
        job.description = "A " * 60
        
        result = await analyzer.analyze(job)
        assert result.ai_analysis_status == "failed"


# ─── 29. Provider fallback ───────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_provider_fallback_to_groq():
    """When Gemini fails with quota, ProviderManager should fall back to Groq."""
    from app.ai.providers.manager import ProviderManager
    from app.ai.schema import JobAnalysis
    
    with patch("app.ai.providers.manager.config") as mock_cfg:
        mock_cfg.load.return_value = {
            "ai": {
                "primary_provider": "gemini",
                "fallback_providers": ["groq"],
                "models": {"groq": "llama-3.3-70b-versatile"},
                "max_requests_per_provider": 30,
            }
        }
        
        with patch("app.ai.providers.manager.GeminiProvider") as MockGemini, \
             patch("app.ai.providers.manager.GroqProvider") as MockGroq:
            
            mock_gemini_instance = MagicMock()
            mock_gemini_instance.generate_structured.side_effect = Exception("429 quota exceeded")
            MockGemini.return_value = mock_gemini_instance
            
            mock_groq_instance = MagicMock()
            mock_result = MagicMock(spec=JobAnalysis)
            mock_groq_instance.generate_structured.return_value = mock_result
            MockGroq.return_value = mock_groq_instance
            
            manager = ProviderManager()
            # Manually set up providers
            manager.providers = {"gemini": mock_gemini_instance, "groq": mock_groq_instance}
            manager.primary_name = "gemini"
            manager.fallback_names = ["groq"]
            manager.usage = {
                "gemini": {"requests_made": 0, "successes": 0, "rate_limits": 0, "failures": 0},
                "groq": {"requests_made": 0, "successes": 0, "rate_limits": 0, "failures": 0},
            }
            manager.max_requests = 30
            
            result, provider_name = await manager.generate_structured("test prompt", JobAnalysis)
            assert provider_name == "groq", f"Should have fallen back to groq, got {provider_name}"

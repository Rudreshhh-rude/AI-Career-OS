import importlib
import inspect
from pathlib import Path
from app.sources.base import JobSource

class SourceManager:

    def __init__(self):
        self.sources = []
        self._load_plugins()

    def _load_plugins(self):
        sources_dir = Path(__file__).parent
        
        for file in sources_dir.rglob("*.py"):
            if file.name in ("__init__.py", "base.py", "manager.py"):
                continue
                
            # Convert path to module name (e.g., app.sources.remotive)
            rel_path = file.relative_to(sources_dir.parent.parent)
            module_name = str(rel_path).replace("\\", ".").replace("/", ".")[:-3]
            
            try:
                module = importlib.import_module(module_name)
                for name, obj in inspect.getmembers(module, inspect.isclass):
                    if issubclass(obj, JobSource) and obj != JobSource:
                        # Ensure we don't load the same class twice if imported elsewhere
                        if not any(isinstance(s, obj) for s in self.sources):
                            self.sources.append(obj())
            except Exception as e:
                print(f"Error loading plugin {module_name}: {e}")

    async def fetch_all_jobs(self, session):
        from app.config.manager import config
        from app.utils.async_tools import run_parallel
        from app.utils.logger import logger
        
        network_cfg = config.load("network.yaml") or {}
        net = network_cfg.get("network", {})
        max_concurrent = net.get("max_concurrent_sources", 5)
        
        jobs = []
        logger.info("Fetching jobs from sources concurrently...")
        
        tasks = []
        for source in self.sources:
            tasks.append(self._fetch_and_report(source, session))
            
        results = await run_parallel(tasks, max_concurrent=max_concurrent, return_exceptions=True)
        
        for result in results:
            if isinstance(result, list):
                jobs.extend(result)
                
        from app.utils.text import clean_url
        for j in jobs:
            j.url = clean_url(j.url)
                
        return jobs

    async def _fetch_and_report(self, source, session):
        from app.utils.logger import logger
        try:
            name = source.name.ljust(14)
        except Exception:
            name = source.__class__.__name__.ljust(14)
            
        try:
            source_jobs = await source.fetch_jobs(session)
            logger.info(f"{name} [OK] {len(source_jobs)} jobs")
            return source_jobs
        except NotImplementedError:
            logger.info(f"{name} [SKIPPED]")
            return []
        except Exception as e:
            logger.error(f"{name} [FAILED] ({e})")
            return []
from pathlib import Path

class ResumeManager:
    def __init__(self):
        self.base = Path("config")
        
    def load_resume(self) -> str:
        try:
            with open(self.base / "resume.md", "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return ""
            
    def load_projects(self) -> str:
        try:
            with open(self.base / "projects.md", "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return ""
            
    def get_full_context(self) -> str:
        resume = self.load_resume()
        projects = self.load_projects()
        return f"RESUME:\n{resume}\n\nPROJECTS:\n{projects}"

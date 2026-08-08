import yaml
from pathlib import Path


class ConfigManager:

    def __init__(self):
        self.base = Path("config")
        self._cache = {}


    def load(self, filename):
        if filename in self._cache:
            return self._cache[filename]
            
        with open(
            self.base / filename,
            "r",
            encoding="utf-8"
        ) as f:
            data = yaml.safe_load(f)
            self._cache[filename] = data
            return data


config = ConfigManager()

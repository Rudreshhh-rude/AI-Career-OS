from pathlib import Path
import yaml


class Settings:

    def __init__(self):

        config_path = Path("config/settings.yaml")

        with open(config_path, "r", encoding="utf-8") as f:
            self.data = yaml.safe_load(f)

    def get(self, *keys):

        value = self.data

        for key in keys:
            value = value[key]

        return value


settings = Settings()
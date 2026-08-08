from app.config.manager import config

class ConfigurationValidator:
    def validate(self):
        print("Validating configuration...")
        self._validate_profile()
        self._validate_settings()
        self._validate_network()
        self._validate_sources()
        print("Configuration OK.")

    def _validate_profile(self):
        data = config.load("profile.yaml")
        if not data:
            raise ValueError("profile.yaml is empty or invalid.")
        assert "candidate" in data, "Missing 'candidate' in profile.yaml"
        assert "priority_companies" in data["candidate"], "Missing 'priority_companies' in profile.yaml"
        assert "blacklist" in data["candidate"], "Missing 'blacklist' in profile.yaml"

    def _validate_settings(self):
        data = config.load("settings.yaml")
        if not data:
            raise ValueError("settings.yaml is empty or invalid.")
        assert "thresholds" in data, "Missing 'thresholds' in settings.yaml"
        t = data["thresholds"]
        assert isinstance(t.get("rule_matcher_min_score"), int), "rule_matcher_min_score must be int"
        
        assert "ai" in data, "Missing 'ai' in settings.yaml"
        a = data["ai"]
        assert isinstance(a.get("max_jobs_per_run"), int), "max_jobs_per_run must be int"
        
        assert "cache" in data, "Missing 'cache' in settings.yaml"

    def _validate_network(self):
        data = config.load("network.yaml")
        if not data:
            raise ValueError("network.yaml is empty or invalid.")
        assert "network" in data, "Missing 'network' block in network.yaml"
        n = data["network"]
        assert isinstance(n.get("timeout_seconds"), int), "timeout_seconds must be int"
        assert isinstance(n.get("max_concurrent_sources"), int), "max_concurrent_sources must be int"

    def _validate_sources(self):
        data = config.load("sources.yaml")
        if not data:
            raise ValueError("sources.yaml is empty or invalid.")
        assert isinstance(data.get("lever", []), list), "lever sources must be list"
        assert isinstance(data.get("greenhouse", []), list), "greenhouse sources must be list"

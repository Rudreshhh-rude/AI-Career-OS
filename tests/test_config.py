import pytest
from app.config.manager import ConfigManager
from unittest.mock import patch, mock_open

def test_config_manager_caching():
    manager = ConfigManager()
    
    mock_yaml = "key: value"
    
    with patch("builtins.open", mock_open(read_data=mock_yaml)) as mock_file:
        with patch("yaml.safe_load", return_value={"key": "value"}):
            # First load should read from file
            data1 = manager.load("test.yaml")
            assert data1["key"] == "value"
            assert mock_file.call_count == 1
            
            # Second load should use cache
            data2 = manager.load("test.yaml")
            assert data2["key"] == "value"
            assert mock_file.call_count == 1  # Still 1!

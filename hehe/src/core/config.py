import os
import yaml
from typing import Any, Dict

class PipelineConfig:
    def __init__(self, config_path: str = "config/pipeline_config.yaml"):
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
            
        with open(config_path, "r") as f:
            self._data = yaml.safe_load(f) or {}

    def get(self, key_path: str, default: Any = None) -> Any:
        """Retrieves config parameters using dot notation, e.g., 'apis.openai.model'."""
        keys = key_path.split(".")
        val = self._data
        for k in keys:
            if isinstance(val, dict) and k in val:
                val = val[k]
            else:
                return default
        return val

    @property
    def raw_data(self) -> Dict[str, Any]:
        return self._data

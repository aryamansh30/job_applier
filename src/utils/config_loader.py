import yaml
from pathlib import Path
from loguru import logger

class ConfigLoader:
    @staticmethod
    def load(config_path: str) -> dict:
        try:
            with open(config_path, 'r') as file:
                config = yaml.safe_load(file)
                logger.info("Configuration loaded successfully")
                return config
        except Exception as e:
            logger.error(f"Failed to load config: {str(e)}")
            return None
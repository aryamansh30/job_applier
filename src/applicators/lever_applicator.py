"""
Lever Applicator
Handles automated job applications on Lever.co platform
"""

from .generic_applicator import GenericApplicator
from loguru import logger


class LeverApplicator(GenericApplicator):
    """Handles job applications on Lever platform"""
    
    def apply(self, driver, job: dict) -> bool:
        """Apply to a job on Lever"""
        logger.info(f"Applying via Lever to: {job['title']}")
        
        # Lever uses similar patterns to generic
        # Can be extended with Lever-specific logic later
        return super().apply(driver, job)
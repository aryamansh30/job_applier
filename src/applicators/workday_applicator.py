"""
Workday Applicator
Handles automated job applications on Workday platform
"""

from .generic_applicator import GenericApplicator
from loguru import logger


class WorkdayApplicator(GenericApplicator):
    """Handles job applications on Workday platform"""
    
    def apply(self, driver, job: dict) -> bool:
        """Apply to a job on Workday"""
        logger.info(f"Applying via Workday to: {job['title']}")
        
        # Workday uses similar patterns to generic, with some specific handling
        # For now, use generic applicator as base
        return super().apply(driver, job)
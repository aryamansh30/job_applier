"""
Application Manager - Core automation engine
Handles the main workflow for job application automation
"""

import time
import random
import platform
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import WebDriverException
from webdriver_manager.chrome import ChromeDriverManager
from webdriver_manager.core.os_manager import ChromeType
from fake_useragent import UserAgent
from loguru import logger
import pandas as pd

from ..scrapers.google_jobs_scraper import GoogleJobsScraper
from ..scrapers.intern_list_scraper import InternListScraper
from ..applicators.workday_applicator import WorkdayApplicator
from ..applicators.greenhouse_applicator import GreenhouseApplicator
from ..applicators.lever_applicator import LeverApplicator
from ..applicators.generic_applicator import GenericApplicator
from ..utils.ai_assistant import AIAssistant
from ..utils.captcha_solver import CaptchaSolver


class ApplicationManager:
    """Main application manager that orchestrates the job application process"""
    
    def __init__(self, config: Dict, database, dry_run: bool = False):
        self.config = config
        self.db = database
        self.dry_run = dry_run
        self.driver = None
        self.ua = UserAgent()
        self.applications_count = 0
        self.max_applications = config.get('settings', {}).get('max_applications_per_day', 50)
        self.session_id = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Initialize components
        self.ai_assistant = None
        if config.get('settings', {}).get('use_ollama', False):
            self.ai_assistant = AIAssistant(config)
        
        self.captcha_solver = CaptchaSolver()
        
        # Initialize scrapers
        self.google_scraper = GoogleJobsScraper(config)
        self.intern_list_scraper = InternListScraper(config)
        
        # Initialize applicators
        self.applicators = {
            'workday': WorkdayApplicator(config, self.ai_assistant),
            'greenhouse': GreenhouseApplicator(config, self.ai_assistant),
            'lever': LeverApplicator(config, self.ai_assistant),
            'generic': GenericApplicator(config, self.ai_assistant)
        }
        
        # Create necessary directories
        self._create_directories()
        
    def _create_directories(self):
        """Create necessary directories for operation"""
        dirs = [
            Path('./logs'),
            Path('./screenshots'),
            Path('./documents'),
            Path('./data')
        ]
        for dir_path in dirs:
            dir_path.mkdir(parents=True, exist_ok=True)
    
    def _init_driver(self) -> webdriver.Chrome:
        """Initialize Chrome WebDriver with stealth settings"""
        logger.info("Initializing Chrome WebDriver...")
        
        options = Options()
        
        # Add stealth options
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # Set user agent
        user_agent = self.config.get('browser', {}).get('user_agent', self.ua.random)
        options.add_argument(f'user-agent={user_agent}')
        
        # Window size
        window_size = self.config.get('browser', {}).get('window_size', '1920,1080')
        options.add_argument(f'--window-size={window_size}')
        
        # Headless mode
        if self.config.get('settings', {}).get('headless_browser', False):
            options.add_argument('--headless')
            options.add_argument('--disable-gpu')
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
        
        # Additional options for stability
        options.add_argument('--disable-web-security')
        options.add_argument('--disable-features=VizDisplayCompositor')
        options.add_argument('--disable-extensions')
        prefs = {
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": False,
            "profile.default_content_setting_values.notifications": 2,
            "profile.default_content_settings.popups": 0,
        }
        options.add_experimental_option("prefs", prefs)
        
        # Detect system architecture and handle ChromeDriver accordingly
        system = platform.system()
        machine = platform.machine()
        
        try:
            if system == "Darwin" and machine == "arm64":
                # For Apple Silicon Macs
                logger.info("Detected Apple Silicon Mac, configuring ChromeDriver...")
                
                # Try to use system Chrome first
                chrome_paths = [
                    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                    "/Applications/Chromium.app/Contents/MacOS/Chromium",
                ]
                
                chrome_binary = None
                for path in chrome_paths:
                    if Path(path).exists():
                        chrome_binary = path
                        logger.info(f"Found Chrome at: {path}")
                        break
                
                if chrome_binary:
                    options.binary_location = chrome_binary
                
                # Use ChromeDriverManager with proper configuration
                try:
                    # Try to get ChromeDriver for Chrome
                    service = Service(ChromeDriverManager(driver_version="latest").install())
                except Exception as e:
                    logger.warning(f"Failed to get ChromeDriver automatically: {e}")
                    # Try alternative approach
                    logger.info("Attempting alternative ChromeDriver setup...")
                    
                    # Download ChromeDriver for ARM64 specifically
                    import subprocess
                    import os
                    
                    # Check if chromedriver exists in PATH
                    chromedriver_path = None
                    try:
                        result = subprocess.run(['which', 'chromedriver'], capture_output=True, text=True)
                        if result.returncode == 0:
                            chromedriver_path = result.stdout.strip()
                            logger.info(f"Found chromedriver in PATH: {chromedriver_path}")
                    except:
                        pass
                    
                    if not chromedriver_path:
                        # Try to install via Homebrew if available
                        try:
                            subprocess.run(['brew', '--version'], check=True, capture_output=True)
                            logger.info("Homebrew detected, installing chromedriver...")
                            subprocess.run(['brew', 'install', '--cask', 'chromedriver'], check=True)
                            chromedriver_path = '/opt/homebrew/bin/chromedriver'
                        except:
                            logger.warning("Homebrew not available or chromedriver installation failed")
                    
                    if chromedriver_path and Path(chromedriver_path).exists():
                        service = Service(chromedriver_path)
                    else:
                        # Last resort: manual download instructions
                        raise WebDriverException(
                            "ChromeDriver not found for Apple Silicon. Please install it manually:\n"
                            "1. Using Homebrew: brew install --cask chromedriver\n"
                            "2. Or download from: https://chromedriver.chromium.org/downloads\n"
                            "   - Download the Mac ARM64 version\n"
                            "   - Extract and move to /usr/local/bin/\n"
                            "   - Run: xattr -d com.apple.quarantine /usr/local/bin/chromedriver"
                        )
            else:
                # For other systems (Windows, Linux, Intel Macs)
                service = Service(ChromeDriverManager().install())
            
            # Create driver
            driver = webdriver.Chrome(service=service, options=options)
            
            # Execute stealth scripts
            driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            driver.execute_cdp_cmd('Network.setUserAgentOverride', {
                "userAgent": user_agent
            })
            
            logger.info("WebDriver initialized successfully")
            return driver
            
        except WebDriverException as e:
            logger.error(f"WebDriver initialization failed: {str(e)}")
            
            # Provide helpful instructions based on the system
            if system == "Darwin" and machine == "arm64":
                logger.error(
                    "\n\n=== SOLUTION FOR APPLE SILICON MAC ===\n"
                    "Please follow these steps to fix ChromeDriver:\n\n"
                    "Option 1: Install via Homebrew (Recommended)\n"
                    "1. Install Homebrew if not installed: /bin/bash -c \"$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\"\n"
                    "2. Install ChromeDriver: brew install --cask chromedriver\n"
                    "3. Allow ChromeDriver in Security Settings:\n"
                    "   - Go to System Settings > Privacy & Security\n"
                    "   - Look for ChromeDriver and click 'Allow Anyway'\n"
                    "4. Run in terminal: xattr -d com.apple.quarantine $(which chromedriver)\n\n"
                    "Option 2: Manual Installation\n"
                    "1. Go to https://googlechromelabs.github.io/chrome-for-testing/\n"
                    "2. Download ChromeDriver for Mac ARM64\n"
                    "3. Extract and move to /usr/local/bin/\n"
                    "4. Run: sudo xattr -d com.apple.quarantine /usr/local/bin/chromedriver\n"
                    "5. Run: sudo chmod +x /usr/local/bin/chromedriver\n\n"
                    "After installation, run the script again.\n"
                    "======================================\n"
                )
            raise e
    
    def process_google_jobs(self, search_url: str):
        """Process jobs from Google search results"""
        logger.info(f"Processing Google Jobs from: {search_url}")
        
        if not self.driver:
            self.driver = self._init_driver()
        
        try:
            # Scrape job listings
            jobs = self.google_scraper.scrape_jobs(self.driver, search_url)
            logger.info(f"Found {len(jobs)} job listings")
            
            # Process each job
            for job in jobs:
                if self.applications_count >= self.max_applications:
                    logger.info("Reached maximum applications limit")
                    break
                
                # Check if already applied
                if self.db.is_applied(job['url']):
                    logger.info(f"Already applied to: {job['title']} at {job['company']}")
                    continue
                
                # Apply to job
                self._apply_to_job(job)
                
                # Random delay between applications
                delay = self.config.get('settings', {}).get('delay_between_applications', 30)
                time.sleep(random.uniform(delay * 0.8, delay * 1.2))
                
        except Exception as e:
            logger.error(f"Error processing Google jobs: {str(e)}")
            self._take_screenshot('google_jobs_error')
    
    def process_intern_list(self, url: str):
        """Process jobs from intern-list.com"""
        logger.info(f"Processing Intern List from: {url}")
        
        if not self.driver:
            self.driver = self._init_driver()
        
        try:
            # Scrape job listings
            jobs = self.intern_list_scraper.scrape_jobs(self.driver, url)
            logger.info(f"Found {len(jobs)} job listings")
            
            # Process each job
            for job in jobs:
                if self.applications_count >= self.max_applications:
                    logger.info("Reached maximum applications limit")
                    break
                
                # Check if already applied
                if self.db.is_applied(job['url']):
                    logger.info(f"Already applied to: {job['title']} at {job['company']}")
                    continue
                
                # Apply to job
                self._apply_to_job(job)
                
                # Random delay between applications
                delay = self.config.get('settings', {}).get('delay_between_applications', 30)
                time.sleep(random.uniform(delay * 0.8, delay * 1.2))
                
        except Exception as e:
            logger.error(f"Error processing Intern List: {str(e)}")
            self._take_screenshot('intern_list_error')
    
    def _apply_to_job(self, job: Dict):
        """Apply to a specific job"""
        logger.info(f"Applying to: {job['title']} at {job['company']}")
        
        if self.dry_run:
            logger.info("DRY RUN: Would apply to job")
            self.applications_count += 1
            return
        
        try:
            # Determine which applicator to use
            applicator = self._get_applicator(job['url'])
            
            # Navigate to job page
            self.driver.get(job['url'])
            time.sleep(random.uniform(3, 5))
            
            # Take screenshot before applying
            if self.config.get('settings', {}).get('save_screenshots', True):
                self._take_screenshot(f"before_{job['company']}_{job['title']}")
            
            # Apply using appropriate applicator
            success = applicator.apply(self.driver, job)
            
            if success:
                logger.success(f"Successfully applied to {job['title']} at {job['company']}")
                self.applications_count += 1
                
                # Save to database
                self.db.save_application({
                    'job_title': job['title'],
                    'company': job['company'],
                    'url': job['url'],
                    'location': job.get('location', 'Unknown'),
                    'applied_at': datetime.now().isoformat(),
                    'status': 'applied',
                    'session_id': self.session_id
                })
                
                # Take screenshot after applying
                if self.config.get('settings', {}).get('save_screenshots', True):
                    self._take_screenshot(f"after_{job['company']}_{job['title']}")
            else:
                logger.warning(f"Failed to apply to {job['title']} at {job['company']}")
                
                # Save failed application
                self.db.save_application({
                    'job_title': job['title'],
                    'company': job['company'],
                    'url': job['url'],
                    'location': job.get('location', 'Unknown'),
                    'applied_at': datetime.now().isoformat(),
                    'status': 'failed',
                    'session_id': self.session_id
                })
                
        except Exception as e:
            logger.error(f"Error applying to job: {str(e)}")
            self._take_screenshot(f"error_{job['company']}_{job['title']}")
    
    def _get_applicator(self, url: str):
        """Determine which applicator to use based on URL"""
        url_lower = url.lower()
        
        if 'myworkdayjobs.com' in url_lower:
            return self.applicators['workday']
        elif 'greenhouse.io' in url_lower:
            return self.applicators['greenhouse']
        elif 'lever.co' in url_lower:
            return self.applicators['lever']
        else:
            return self.applicators['generic']
    
    def _take_screenshot(self, name: str):
        """Take a screenshot for debugging"""
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"./screenshots/{timestamp}_{name}.png"
            self.driver.save_screenshot(filename)
            logger.debug(f"Screenshot saved: {filename}")
        except Exception as e:
            logger.error(f"Failed to take screenshot: {str(e)}")
    
    def test_setup(self):
        """Test the setup and configuration"""
        logger.info("Running setup test...")
        
        # Test WebDriver
        try:
            self.driver = self._init_driver()
            self.driver.get("https://www.google.com")
            logger.success("✓ WebDriver working")
        except Exception as e:
            logger.error(f"✗ WebDriver failed: {str(e)}")
            return
        
        # Test AI Assistant
        if self.ai_assistant:
            try:
                response = self.ai_assistant.test_connection()
                if response:
                    logger.success("✓ AI Assistant (Ollama) connected")
                else:
                    logger.warning("✗ AI Assistant (Ollama) not responding")
            except Exception as e:
                logger.error(f"✗ AI Assistant failed: {str(e)}")
        
        # Test database
        try:
            test_app = {
                'job_title': 'Test Position',
                'company': 'Test Company',
                'url': 'https://test.com',
                'location': 'Test Location',
                'applied_at': datetime.now().isoformat(),
                'status': 'test',
                'session_id': 'test'
            }
            self.db.save_application(test_app)
            logger.success("✓ Database working")
        except Exception as e:
            logger.error(f"✗ Database failed: {str(e)}")
        
        logger.info("Setup test complete")
    
    def resume_session(self):
        """Resume from the last session"""
        logger.info("Resuming from last session...")
        last_session = self.db.get_last_session()
        if last_session:
            self.applications_count = last_session.get('count', 0)
            logger.info(f"Resuming with {self.applications_count} applications already submitted")
    
    def display_summary(self):
        """Display summary of applications"""
        logger.info("=" * 50)
        logger.info("APPLICATION SUMMARY")
        logger.info("=" * 50)
        logger.info(f"Total applications submitted: {self.applications_count}")
        
        # Get statistics from database
        stats = self.db.get_statistics(self.session_id)
        logger.info(f"Successful: {stats.get('successful', 0)}")
        logger.info(f"Failed: {stats.get('failed', 0)}")
        logger.info("=" * 50)
    
    def cleanup(self):
        """Clean up resources"""
        logger.info("Cleaning up...")
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass
        logger.info("Cleanup complete")
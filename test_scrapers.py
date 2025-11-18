#!/usr/bin/env python3
"""
Test script to verify the fixed scrapers work correctly
Run this to test the scraping functionality before running the full automation
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
import time
from loguru import logger

# Import the scrapers
from src.scrapers.google_jobs_scraper import GoogleJobsScraper
from src.scrapers.intern_list_scraper import InternListScraper

def setup_driver():
    """Setup Chrome driver for testing"""
    options = Options()
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    options.add_argument('--window-size=1920,1080')
    
    # Use the system chromedriver
    driver = webdriver.Chrome(options=options)
    return driver

def test_google_scraper():
    """Test Google Jobs scraper"""
    print("\n" + "="*50)
    print("Testing Google Jobs Scraper")
    print("="*50)
    
    driver = setup_driver()
    config = {
        'preferences': {
            'job_titles': ['Software Engineering Intern', 'Software Developer Intern', 'SWE Intern']
        }
    }
    
    scraper = GoogleJobsScraper(config)
    
    # Test URL - searching for recent software intern positions
    test_url = "https://www.google.com/search?q=(site:myworkdayjobs.com+OR+site:greenhouse.io+OR+site:lever.co+OR+site:icims.com+OR+site:smartrecruiters.com)+(Software+Engineering+Intern+OR+SWE+Intern)&tbs=qdr:w"
    
    try:
        jobs = scraper.scrape_jobs(driver, test_url)
        
        print(f"\nFound {len(jobs)} jobs from Google search")
        
        # Display first 5 jobs
        for i, job in enumerate(jobs[:5], 1):
            print(f"\n--- Job {i} ---")
            print(f"Title: {job.get('title', 'N/A')}")
            print(f"Company: {job.get('company', 'N/A')}")
            print(f"Location: {job.get('location', 'N/A')}")
            print(f"URL: {job.get('url', 'N/A')[:100]}...")
            
    except Exception as e:
        print(f"Error: {str(e)}")
    finally:
        driver.quit()
    
    return len(jobs) if 'jobs' in locals() else 0

def test_intern_list_scraper():
    """Test Intern List scraper"""
    print("\n" + "="*50)
    print("Testing Intern List Scraper")
    print("="*50)
    
    driver = setup_driver()
    config = {
        'preferences': {
            'job_titles': ['Software Engineering Intern', 'Software Developer Intern', 'SWE Intern']
        }
    }
    
    scraper = InternListScraper(config)
    
    test_url = "https://www.intern-list.com"
    
    try:
        jobs = scraper.scrape_jobs(driver, test_url)
        
        print(f"\nFound {len(jobs)} jobs from Intern List")
        
        # Display first 5 jobs
        for i, job in enumerate(jobs[:5], 1):
            print(f"\n--- Job {i} ---")
            print(f"Title: {job.get('title', 'N/A')}")
            print(f"Company: {job.get('company', 'N/A')}")
            print(f"Location: {job.get('location', 'N/A')}")
            print(f"Work Model: {job.get('work_model', 'N/A')}")
            print(f"Posted: {job.get('posted_date', 'N/A')}")
            print(f"URL: {job.get('url', 'N/A')[:100]}...")
            
    except Exception as e:
        print(f"Error: {str(e)}")
    finally:
        driver.quit()
    
    return len(jobs) if 'jobs' in locals() else 0

def main():
    """Run all tests"""
    print("\n" + "="*60)
    print(" Job Scraper Test Suite")
    print("="*60)
    
    # Configure logging
    logger.remove()
    logger.add(sys.stderr, level="INFO")
    
    # Test Google scraper
    google_count = test_google_scraper()
    
    # Wait between tests
    print("\nWaiting 3 seconds before next test...")
    time.sleep(3)
    
    # Test Intern List scraper
    intern_count = test_intern_list_scraper()
    
    # Summary
    print("\n" + "="*60)
    print(" Test Summary")
    print("="*60)
    print(f"Google Jobs: {'✅ PASSED' if google_count > 0 else '❌ FAILED'} ({google_count} jobs found)")
    print(f"Intern List: {'✅ PASSED' if intern_count > 0 else '❌ FAILED'} ({intern_count} jobs found)")
    print("="*60)
    
    if google_count == 0 or intern_count == 0:
        print("\n⚠️  Some scrapers failed. Please check the error messages above.")
        print("Common issues:")
        print("1. Website structure may have changed")
        print("2. Network connectivity issues")
        print("3. Anti-bot detection")
        return 1
    else:
        print("\n✅ All scrapers working correctly!")
        print("You can now run the full automation with: python main.py")
        return 0

if __name__ == "__main__":
    sys.exit(main())
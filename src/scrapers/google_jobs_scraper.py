"""
Google Jobs Scraper - Fixed Version with 5 page limit
Handles current Google search result structure
"""

import time
import random
from typing import List, Dict
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from loguru import logger
from bs4 import BeautifulSoup
import re


class GoogleJobsScraper:
    """Scraper for Google Jobs search results"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.max_pages = 5  # Limited to 5 pages as requested
        
    def scrape_jobs(self, driver, search_url: str) -> List[Dict]:
        """Scrape job listings from Google search results"""
        jobs = []
        
        try:
            # Navigate to search URL
            logger.info(f"Navigating to: {search_url}")
            driver.get(search_url)
            time.sleep(random.uniform(3, 5))
            
            # Handle cookie consent if present
            self._handle_cookie_consent(driver)
            
            # Take screenshot for debugging
            try:
                driver.save_screenshot('screenshots/google_search_initial.png')
                logger.debug("Screenshot saved: google_search_initial.png")
            except:
                pass
            
            page = 1
            while page <= self.max_pages:
                logger.info(f"Scraping Google search page {page} of max {self.max_pages}")
                
                # Wait for results to load
                time.sleep(2)
                
                # Extract jobs from current page
                page_jobs = self._extract_jobs_from_page(driver)
                jobs.extend(page_jobs)
                logger.info(f"Found {len(page_jobs)} jobs on page {page}")
                
                # Break if we have enough jobs (limit to reasonable number)
                if len(jobs) >= 100:
                    logger.info("Reached 100 jobs limit, stopping")
                    break
                
                # Try to go to next page
                if page < self.max_pages:  # Only try if not on last page
                    if not self._go_to_next_page(driver):
                        logger.info("No more pages available")
                        break
                else:
                    logger.info(f"Reached maximum page limit of {self.max_pages}")
                    break
                
                page += 1
                time.sleep(random.uniform(2, 4))
            
        except Exception as e:
            logger.error(f"Error scraping Google jobs: {str(e)}")
        
        logger.info(f"Total jobs scraped from Google: {len(jobs)}")
        return jobs
    
    def _handle_cookie_consent(self, driver):
        """Handle Google's cookie consent dialog if present"""
        try:
            # Look for common cookie consent buttons
            consent_buttons = [
                "//button[contains(text(), 'Accept all')]",
                "//button[contains(text(), 'I agree')]",
                "//button[@id='L2AGLb']",
                "//button[contains(text(), 'Reject all')]",
            ]
            
            for xpath in consent_buttons:
                try:
                    button = driver.find_element(By.XPATH, xpath)
                    if button.is_displayed():
                        button.click()
                        time.sleep(1)
                        logger.debug("Cookie consent handled")
                        break
                except:
                    continue
        except:
            pass
    
    def _extract_jobs_from_page(self, driver) -> List[Dict]:
        """Extract job listings from the current page"""
        jobs = []
        
        try:
            # Wait for the main content to load
            time.sleep(2)
            
            # Try multiple selectors for Google search results
            result_selectors = [
                "//div[@class='g']",  # Standard search result
                "//div[@class='tF2Cxc']",  # Alternative result class
                "//div[@data-hveid]//a[@href and contains(@href, 'http')]",  # Links with tracking
                "//div[@id='search']//div[@class='g']",  # Results in search container
                "//div[@id='rso']//div[@class='g']",  # Results in rso container
            ]
            
            search_results = []
            for selector in result_selectors:
                try:
                    elements = driver.find_elements(By.XPATH, selector)
                    if elements:
                        logger.debug(f"Found {len(elements)} results using selector: {selector}")
                        search_results = elements
                        break
                except:
                    continue
            
            if not search_results:
                logger.warning("No search results found with standard selectors, trying alternative approach")
                # Try to get all links that match our job board patterns
                all_links = driver.find_elements(By.XPATH, "//a[@href]")
                search_results = [link for link in all_links if self._is_job_board_link(link.get_attribute('href'))]
                logger.debug(f"Found {len(search_results)} job board links")
            
            for result in search_results:
                try:
                    job = self._parse_search_result(driver, result)
                    if job and self._is_valid_job_listing(job):
                        jobs.append(job)
                        logger.debug(f"Found job: {job['title']} at {job['company']}")
                except Exception as e:
                    logger.debug(f"Error parsing search result: {str(e)}")
                    continue
            
            # If still no results, try parsing the entire page HTML
            if not jobs:
                logger.info("Trying BeautifulSoup parsing as fallback")
                soup = BeautifulSoup(driver.page_source, 'html.parser')
                
                # Look for job board links
                for link in soup.find_all('a', href=True):
                    href = link['href']
                    if self._is_job_board_link(href):
                        job = {
                            'url': href if href.startswith('http') else f"https://www.google.com{href}",
                            'title': self._extract_title_from_link(link),
                            'company': self._extract_company_from_url(href),
                            'location': 'Location not specified',
                            'snippet': link.get_text(strip=True)[:200]
                        }
                        if job['title'] and job['url']:
                            jobs.append(job)
                            logger.debug(f"Found job via BeautifulSoup: {job['title']}")
            
        except Exception as e:
            logger.error(f"Error extracting jobs from page: {str(e)}")
        
        return jobs
    
    def _parse_search_result(self, driver, result) -> Dict:
        """Parse a single search result element"""
        job = {}
        
        try:
            # If result is a link element directly
            if result.tag_name == 'a':
                job['url'] = result.get_attribute('href')
                job['title'] = result.text or result.get_attribute('aria-label') or ''
                
            else:
                # Look for link within the result
                try:
                    link_elem = result.find_element(By.XPATH, ".//a[@href]")
                    job['url'] = link_elem.get_attribute('href')
                except:
                    # Try h3 > a structure (common in Google results)
                    try:
                        link_elem = result.find_element(By.XPATH, ".//h3/parent::a")
                        job['url'] = link_elem.get_attribute('href')
                    except:
                        return None
                
                # Extract title
                try:
                    title_elem = result.find_element(By.XPATH, ".//h3")
                    job['title'] = title_elem.text
                except:
                    job['title'] = link_elem.text if 'link_elem' in locals() else ''
                
                # Extract snippet/description
                try:
                    snippet_elem = result.find_element(By.XPATH, ".//span[contains(@class, 'aCOpRe') or contains(@class, 'VwiC3b')]")
                    job['snippet'] = snippet_elem.text
                except:
                    job['snippet'] = ''
            
            # Only process if URL is from a job board
            if not self._is_job_board_link(job.get('url', '')):
                return None
            
            # Extract company from URL or text
            job['company'] = self._extract_company_from_url(job.get('url', ''))
            
            # Extract location if possible
            job['location'] = self._extract_location_from_text(job.get('snippet', ''))
            
            # Clean up title
            if job.get('title'):
                job['title'] = self._clean_job_title(job['title'])
            
            # Set defaults
            if not job.get('title'):
                # Try to extract from URL
                job['title'] = self._extract_title_from_url(job.get('url', ''))
            
        except Exception as e:
            logger.debug(f"Error parsing result: {str(e)}")
            return None
        
        return job if job.get('url') and job.get('title') else None
    
    def _is_job_board_link(self, url: str) -> bool:
        """Check if URL is from a known job board"""
        if not url:
            return False
        
        job_boards = [
            'myworkdayjobs.com',
            'greenhouse.io',
            'lever.co',
            'icims.com',
            'smartrecruiters.com',
            'taleo.net',
            'jobvite.com',
            'workforcenow.adp.com',
            'bamboohr.com',
            'brassring.com',
            'breezy.hr',
            'bullhorn.com',
            'jazzhr.com',
            'jobdiva.com',
            'successfactors.com',
            'ultipro.com',
            'paylocity.com',
            'careers.jobscore.com',
            'jobs.ashbyhq.com'
        ]
        
        url_lower = url.lower()
        return any(board in url_lower for board in job_boards)
    
    def _extract_title_from_link(self, link_elem) -> str:
        """Extract job title from a link element"""
        # Try to get text content
        title = link_elem.get_text(strip=True) if hasattr(link_elem, 'get_text') else str(link_elem)
        
        # If no text, try aria-label
        if not title and hasattr(link_elem, 'get') and link_elem.get('aria-label'):
            title = link_elem['aria-label']
        
        # Clean up common patterns
        if title:
            title = title.split(' - ')[0]  # Take first part before dash
            title = title.split(' | ')[0]  # Take first part before pipe
            
        return title
    
    def _extract_title_from_url(self, url: str) -> str:
        """Try to extract job title from URL"""
        if not url:
            return "Software Engineering Intern"
        
        # Common patterns in job URLs
        patterns = [
            r'/([^/]+)-intern',
            r'/intern-([^/]+)',
            r'/([^/]+)-internship',
            r'/jobs/([^/]+)',
            r'/position/([^/]+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url.lower())
            if match:
                title = match.group(1).replace('-', ' ').replace('_', ' ')
                return title.title() + " Intern"
        
        return "Software Engineering Intern"
    
    def _extract_company_from_url(self, url: str) -> str:
        """Extract company name from URL"""
        if not url:
            return "Unknown Company"
        
        from urllib.parse import urlparse
        
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            
            # Special cases for job boards
            if 'greenhouse.io' in domain:
                # Format: company.greenhouse.io or boards.greenhouse.io/company
                if 'boards.greenhouse.io' in domain:
                    path_parts = parsed.path.strip('/').split('/')
                    if path_parts:
                        return path_parts[0].replace('-', ' ').title()
                else:
                    parts = domain.split('.')
                    if len(parts) > 2:
                        return parts[0].replace('-', ' ').title()
            
            elif '.myworkdayjobs.com' in domain:
                # Format: company.wd1.myworkdayjobs.com
                parts = domain.split('.')
                if len(parts) > 2:
                    return parts[0].replace('-', ' ').title()
            
            elif 'lever.co' in domain:
                # Format: jobs.lever.co/company
                path = parsed.path.strip('/')
                if path:
                    parts = path.split('/')
                    if parts:
                        return parts[0].replace('-', ' ').title()
            
            elif 'icims.com' in domain:
                # Format: careers-company.icims.com or uscareers-company.icims.com
                if 'careers' in domain:
                    match = re.search(r'careers-([^.]+)', domain)
                    if match:
                        return match.group(1).replace('-', ' ').title()
            
            # Generic extraction
            company = domain.split('.')[0]
            if company in ['www', 'jobs', 'careers', 'boards']:
                company = domain.split('.')[1] if len(domain.split('.')) > 1 else "Unknown"
            
            return company.replace('-', ' ').title()
            
        except:
            return "Unknown Company"
    
    def _extract_location_from_text(self, text: str) -> str:
        """Extract location from text"""
        if not text:
            return "Remote/Various"
        
        # Common location patterns
        patterns = [
            r'(?:in|at)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s*[A-Z]{2})',
            r'Location:\s*([^\n]+)',
            r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s*[A-Z]{2})\s*(?:-|–|\|)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1).strip()
        
        # Check for remote indicators
        if any(word in text.lower() for word in ['remote', 'anywhere', 'virtual', 'distributed']):
            return "Remote"
        
        return "Location not specified"
    
    def _clean_job_title(self, title: str) -> str:
        """Clean and standardize job title"""
        # Remove common suffixes
        title = re.sub(r'\s*[-–]\s*Google Search.*', '', title)
        title = re.sub(r'\s*\|\s*LinkedIn.*', '', title)
        title = re.sub(r'\s*\|\s*Indeed.*', '', title)
        title = re.sub(r'\s*\|\s*Glassdoor.*', '', title)
        title = re.sub(r'\s*[-–]\s*\d+ hours? ago.*', '', title)
        title = re.sub(r'\s*[-–]\s*Apply.*', '', title)
        
        # Remove extra whitespace
        title = ' '.join(title.split())
        
        return title.strip()
    
    def _is_valid_job_listing(self, job: Dict) -> bool:
        """Check if the job listing is valid and relevant"""
        if not job.get('url'):
            return False
        
        # Must be from a job board
        if not self._is_job_board_link(job['url']):
            return False
        
        # Check if title matches preferences (optional)
        preferences = self.config.get('preferences', {})
        job_titles = preferences.get('job_titles', [])
        
        # If no preferences, accept all valid job board links
        if not job_titles:
            return True
        
        # Check if title matches any preference
        title_lower = job.get('title', '').lower()
        for pref in job_titles:
            pref_keywords = pref.lower().split()
            # Check if any keyword matches
            if any(keyword in title_lower for keyword in pref_keywords if len(keyword) > 3):
                return True
        
        # For intern positions, be more lenient
        if 'intern' in title_lower:
            return True
        
        return False
    
    def _go_to_next_page(self, driver) -> bool:
        """Navigate to the next page of results"""
        try:
            # Look for "Next" button
            next_buttons = [
                "//a[@id='pnnext']",
                "//a[contains(@aria-label, 'Next page')]",
                "//span[contains(text(), 'Next')]/parent::a",
                "//a[contains(text(), 'Next')]",
                "//td[@class='b navend']/a[@id='pnnext']"
            ]
            
            for xpath in next_buttons:
                try:
                    next_btn = driver.find_element(By.XPATH, xpath)
                    if next_btn.is_displayed() and next_btn.is_enabled():
                        # Scroll to button
                        driver.execute_script("arguments[0].scrollIntoView(true);", next_btn)
                        time.sleep(1)
                        
                        # Click
                        next_btn.click()
                        logger.debug("Navigated to next page")
                        return True
                except:
                    continue
            
            logger.debug("No next page button found")
            return False
            
        except Exception as e:
            logger.debug(f"Error navigating to next page: {str(e)}")
            return False
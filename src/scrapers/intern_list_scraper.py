"""
Intern List Scraper - Fixed Version for Airtable
Handles the Airtable embedded structure on intern-list.com
"""

import time
import random
from typing import List, Dict
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.common.action_chains import ActionChains
from loguru import logger
from bs4 import BeautifulSoup
import re


class InternListScraper:
    """Scraper for intern-list.com with Airtable support"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.max_jobs = 100  # Maximum number of jobs to scrape
        
    def scrape_jobs(self, driver, url: str) -> List[Dict]:
        """Scrape job listings from intern-list.com"""
        jobs = []
        
        try:
            # Navigate to intern-list
            logger.info(f"Navigating to: {url}")
            driver.get(url)
            time.sleep(random.uniform(5, 7))  # Give more time for Airtable to load
            
            # Handle any popups or modals
            self._handle_popups(driver)
            
            # Wait for Airtable iframe to load
            self._wait_for_airtable(driver)
            
            # Extract jobs from the Airtable
            jobs = self._extract_jobs_from_airtable(driver)
            
        except Exception as e:
            logger.error(f"Error scraping Intern List: {str(e)}")
        
        logger.info(f"Total jobs scraped from Intern List: {len(jobs)}")
        return jobs[:self.max_jobs]
    
    def _handle_popups(self, driver):
        """Handle any popups or modals that might appear"""
        try:
            # Common popup close selectors
            close_selectors = [
                "//button[@aria-label='Close']",
                "//button[contains(@class, 'close')]",
                "//span[contains(text(), '×')]/..",
                "//button[contains(text(), 'No thanks')]",
                "//div[contains(@class, 'modal')]//button[contains(@class, 'close')]"
            ]
            
            for selector in close_selectors:
                try:
                    close_btn = driver.find_element(By.XPATH, selector)
                    if close_btn.is_displayed():
                        close_btn.click()
                        time.sleep(1)
                        logger.debug("Popup closed")
                        break
                except:
                    continue
        except:
            pass
    
    def _wait_for_airtable(self, driver):
        """Wait for Airtable iframe and content to load"""
        try:
            # First check if there's an Airtable iframe
            iframes = driver.find_elements(By.TAG_NAME, "iframe")
            for iframe in iframes:
                src = iframe.get_attribute("src") or ""
                if "airtable" in src.lower():
                    logger.info("Found Airtable iframe, switching to it")
                    driver.switch_to.frame(iframe)
                    time.sleep(2)
                    break
            
            # Wait for the data rows to appear
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.CLASS_NAME, "dataRow"))
            )
            logger.info("Airtable content loaded")
            
        except TimeoutException:
            logger.warning("Timeout waiting for Airtable content")
            # Try to continue anyway
        except Exception as e:
            logger.error(f"Error waiting for Airtable: {str(e)}")
    
    def _extract_jobs_from_airtable(self, driver) -> List[Dict]:
        """Extract job listings from Airtable embedded view"""
        jobs = []
        
        try:
            # Look for data rows in the Airtable structure
            data_rows = driver.find_elements(By.CLASS_NAME, "dataRow")
            
            if not data_rows:
                logger.warning("No data rows found, trying alternative selectors")
                # Try alternative selectors
                data_rows = driver.find_elements(By.XPATH, "//div[contains(@class, 'dataRow')]")
            
            logger.info(f"Found {len(data_rows)} data rows")
            
            # Get the header row to understand column mapping
            headers = self._get_column_headers(driver)
            logger.debug(f"Column headers: {headers}")
            
            # Parse each data row
            for idx, row in enumerate(data_rows):
                try:
                    job = self._parse_airtable_row(row, headers, driver)
                    if job:
                        jobs.append(job)
                        logger.debug(f"Extracted job {idx + 1}: {job.get('title', 'Unknown')} at {job.get('company', 'Unknown')}")
                    
                    # Limit for testing
                    if len(jobs) >= self.max_jobs:
                        break
                        
                except Exception as e:
                    logger.debug(f"Error parsing row {idx}: {str(e)}")
                    continue
            
            # If we're in an iframe, switch back to main content
            try:
                driver.switch_to.default_content()
            except:
                pass
            
        except Exception as e:
            logger.error(f"Error extracting jobs from Airtable: {str(e)}")
            
            # Fallback: Try to extract from page source
            try:
                driver.switch_to.default_content()
            except:
                pass
            
            jobs = self._extract_jobs_fallback(driver)
        
        return jobs
    
    def _get_column_headers(self, driver) -> Dict[int, str]:
        """Get column headers from Airtable to map indices"""
        headers = {}
        
        try:
            # Look for header cells
            header_cells = driver.find_elements(By.XPATH, "//div[contains(@class, 'cell header')]")
            
            for cell in header_cells:
                try:
                    # Get column index from data attribute
                    col_index = cell.get_attribute("data-columnindex")
                    if col_index:
                        col_index = int(col_index)
                        
                        # Get header text
                        header_text = cell.text.strip().lower()
                        if not header_text:
                            # Try to get from inner elements
                            name_elem = cell.find_element(By.CLASS_NAME, "name")
                            header_text = name_elem.text.strip().lower() if name_elem else ""
                        
                        headers[col_index] = header_text
                        
                except Exception as e:
                    logger.debug(f"Error parsing header cell: {str(e)}")
                    continue
            
            # If no headers found, use default mapping based on screenshot
            if not headers:
                headers = {
                    0: "position title",  # First column after row number
                    1: "date",
                    2: "apply",
                    3: "work model",
                    4: "location", 
                    5: "company",
                    6: "hire time",
                    7: "graduate time"
                }
            
        except Exception as e:
            logger.debug(f"Error getting headers: {str(e)}")
            # Use default headers
            headers = {
                0: "position title",
                1: "date",
                2: "apply",
                3: "work model",
                4: "location",
                5: "company"
            }
        
        return headers
    
    def _parse_airtable_row(self, row, headers: Dict, driver) -> Dict:
        """Parse a single Airtable data row"""
        job = {}
        
        try:
            # Get all cells in the row
            cells = row.find_elements(By.XPATH, ".//div[contains(@class, 'cell')]")
            
            if not cells:
                return None
            
            # Parse each cell based on column index
            for cell in cells:
                try:
                    col_index = cell.get_attribute("data-columnindex")
                    if col_index is None:
                        continue
                    
                    col_index = int(col_index)
                    col_name = headers.get(col_index, "").lower()
                    
                    # Get cell content
                    cell_text = cell.text.strip()
                    
                    # Map to job fields based on column name
                    if "position" in col_name or "title" in col_name:
                        # Skip if this is the first column (row number)
                        if col_index > 0:
                            job['title'] = cell_text
                    
                    elif "date" in col_name:
                        job['posted_date'] = cell_text
                    
                    elif "apply" in col_name:
                        # Find Apply button/link
                        try:
                            apply_link = cell.find_element(By.TAG_NAME, "a")
                            job['url'] = apply_link.get_attribute("href")
                            
                            # Store the apply button element for later clicking if needed
                            job['apply_element'] = apply_link
                        except:
                            # Try to find button element
                            try:
                                apply_btn = cell.find_element(By.XPATH, ".//button")
                                onclick = apply_btn.get_attribute("onclick")
                                if onclick:
                                    # Extract URL from onclick
                                    url_match = re.search(r"window\.open\('([^']+)'", onclick)
                                    if url_match:
                                        job['url'] = url_match.group(1)
                                    else:
                                        job['url'] = driver.current_url
                                        job['apply_element'] = apply_btn
                            except:
                                logger.debug(f"No apply button found in cell")
                    
                    elif "work" in col_name and "model" in col_name:
                        job['work_model'] = cell_text
                    
                    elif "location" in col_name:
                        job['location'] = cell_text
                    
                    elif "company" in col_name:
                        job['company'] = cell_text
                    
                    elif "hire" in col_name and "time" in col_name:
                        job['hire_time'] = cell_text
                    
                    elif "graduate" in col_name and "time" in col_name:
                        job['graduate_time'] = cell_text
                    
                    elif "salary" in col_name:
                        job['salary'] = cell_text
                    
                except Exception as e:
                    logger.debug(f"Error parsing cell: {str(e)}")
                    continue
            
            # If we didn't get position title from cells, try to get it from the row
            if not job.get('title'):
                # Try to find the primary cell (usually the first text cell)
                try:
                    primary_cell = row.find_element(By.CLASS_NAME, "primaryCell")
                    job['title'] = primary_cell.text.strip()
                except:
                    # Get first non-empty text cell
                    for cell in cells:
                        text = cell.text.strip()
                        if text and not text.isdigit() and len(text) > 5:
                            job['title'] = text
                            break
            
            # Set defaults for missing fields
            if not job.get('company'):
                job['company'] = "Company Not Specified"
            
            if not job.get('location'):
                job['location'] = "Remote/Various"
            
            if not job.get('url'):
                # If no URL found, skip this job
                return None
            
            # Clean up fields
            for key in ['title', 'company', 'location']:
                if job.get(key):
                    job[key] = self._clean_text(job[key])
            
            # Add description
            work_model = job.get('work_model', 'Not specified')
            job['description'] = f"{work_model} position at {job['company']}"
            
        except Exception as e:
            logger.debug(f"Error parsing Airtable row: {str(e)}")
            return None
        
        return job if job.get('title') and job.get('url') else None
    
    def _extract_jobs_fallback(self, driver) -> List[Dict]:
        """Fallback extraction when Airtable parsing fails"""
        jobs = []
        
        try:
            # Look for any Apply buttons on the page
            apply_buttons = driver.find_elements(By.XPATH, "//a[contains(text(), 'Apply')] | //button[contains(text(), 'Apply')]")
            
            logger.info(f"Found {len(apply_buttons)} apply buttons in fallback mode")
            
            for idx, button in enumerate(apply_buttons[:50]):  # Limit to 50
                try:
                    job = {}
                    
                    # Get URL from button
                    if button.tag_name == 'a':
                        job['url'] = button.get_attribute('href')
                    else:
                        # For buttons, try to get parent link or use current URL
                        parent_link = button.find_element(By.XPATH, "./ancestor::a")
                        job['url'] = parent_link.get_attribute('href') if parent_link else driver.current_url
                    
                    if not job['url']:
                        continue
                    
                    # Try to extract job info from surrounding text
                    try:
                        # Get parent row or container
                        parent = button.find_element(By.XPATH, "./ancestor::div[contains(@class, 'row') or contains(@class, 'dataRow')]")
                        parent_text = parent.text
                        
                        # Extract information from text
                        lines = parent_text.split('\n')
                        
                        # Heuristic: First substantial line might be job title
                        for line in lines:
                            if len(line) > 10 and 'Apply' not in line:
                                job['title'] = line
                                break
                        
                        # Look for company names (usually capitalized)
                        for line in lines:
                            if line and line[0].isupper() and len(line) < 50:
                                if not job.get('title') or line != job['title']:
                                    job['company'] = line
                                    break
                        
                    except:
                        pass
                    
                    # Set defaults
                    if not job.get('title'):
                        job['title'] = f"Software Engineering Intern {idx + 1}"
                    
                    if not job.get('company'):
                        job['company'] = "See Job Posting"
                    
                    job['location'] = "Various Locations"
                    
                    jobs.append(job)
                    
                except Exception as e:
                    logger.debug(f"Error in fallback extraction: {str(e)}")
                    continue
            
        except Exception as e:
            logger.error(f"Error in fallback extraction: {str(e)}")
        
        return jobs
    
    def _clean_text(self, text: str) -> str:
        """Clean and normalize text"""
        if not text:
            return ""
        
        # Remove extra whitespace
        text = ' '.join(text.split())
        
        # Remove special characters at the beginning/end
        text = text.strip('.,;:!? ')
        
        return text
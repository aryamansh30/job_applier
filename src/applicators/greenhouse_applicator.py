"""
Greenhouse Applicator
Handles automated job applications on Greenhouse.io platform
"""

import time
import random
from typing import Dict, Optional
from pathlib import Path
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.common.keys import Keys
from loguru import logger


class GreenhouseApplicator:
    """Handles job applications on Greenhouse platform"""
    
    def __init__(self, config: Dict, ai_assistant=None):
        self.config = config
        self.ai_assistant = ai_assistant
        self.personal_info = config.get('personal', {})
        self.documents = config.get('documents', {})
        self.security = config.get('security_questions', {})
        self.diversity = config.get('diversity', {})
        
    def apply(self, driver, job: Dict) -> bool:
        """Apply to a job on Greenhouse"""
        try:
            logger.info(f"Applying via Greenhouse to: {job['title']}")
            
            # Wait for page to load
            time.sleep(random.uniform(3, 5))
            
            # Check if already applied
            if self._check_already_applied(driver):
                logger.info("Already applied to this position")
                return False
            
            # Find and click apply button
            if not self._click_apply_button(driver):
                logger.warning("Could not find apply button")
                return False
            
            time.sleep(random.uniform(2, 3))
            
            # Fill application form
            success = self._fill_application_form(driver, job)
            
            if success:
                # Submit application
                if self._submit_application(driver):
                    logger.success("Application submitted successfully")
                    return True
                else:
                    logger.warning("Failed to submit application")
                    return False
            else:
                logger.warning("Failed to fill application form")
                return False
                
        except Exception as e:
            logger.error(f"Error applying to Greenhouse job: {str(e)}")
            return False
    
    def _check_already_applied(self, driver) -> bool:
        """Check if already applied to this position"""
        try:
            # Look for "Already applied" indicators
            indicators = [
                "//div[contains(text(), 'already applied')]",
                "//div[contains(text(), 'Application submitted')]",
                "//div[contains(@class, 'applied')]",
                "//button[@disabled and contains(text(), 'Applied')]"
            ]
            
            for xpath in indicators:
                try:
                    element = driver.find_element(By.XPATH, xpath)
                    if element.is_displayed():
                        return True
                except:
                    continue
            
            return False
            
        except Exception:
            return False
    
    def _click_apply_button(self, driver) -> bool:
        """Find and click the apply button"""
        try:
            # Common apply button selectors for Greenhouse
            apply_selectors = [
                "//a[contains(@class, 'postings-btn')]",
                "//button[contains(text(), 'Apply for this job')]",
                "//a[contains(text(), 'Apply Now')]",
                "//button[contains(text(), 'Apply Now')]",
                "//a[@id='apply_button']",
                "//button[@id='apply_button']",
                "//a[contains(@href, '/applications/new')]"
            ]
            
            for selector in apply_selectors:
                try:
                    button = driver.find_element(By.XPATH, selector)
                    if button.is_displayed() and button.is_enabled():
                        driver.execute_script("arguments[0].scrollIntoView(true);", button)
                        time.sleep(1)
                        button.click()
                        logger.debug("Clicked apply button")
                        return True
                except:
                    continue
            
            # Try JavaScript click as fallback
            for selector in apply_selectors:
                try:
                    button = driver.find_element(By.XPATH, selector)
                    driver.execute_script("arguments[0].click();", button)
                    logger.debug("Clicked apply button via JavaScript")
                    return True
                except:
                    continue
            
            return False
            
        except Exception as e:
            logger.error(f"Error clicking apply button: {str(e)}")
            return False
    
    def _fill_application_form(self, driver, job: Dict) -> bool:
        """Fill the Greenhouse application form"""
        try:
            # Wait for form to load
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "form"))
            )
            
            # Fill basic information
            self._fill_basic_info(driver)
            
            # Upload resume
            self._upload_resume(driver)
            
            # Fill custom questions
            self._fill_custom_questions(driver, job)
            
            # Fill demographic information
            self._fill_demographic_info(driver)
            
            return True
            
        except TimeoutException:
            logger.error("Application form did not load")
            return False
        except Exception as e:
            logger.error(f"Error filling form: {str(e)}")
            return False
    
    def _fill_basic_info(self, driver):
        """Fill basic personal information"""
        try:
            # First Name
            self._fill_field(driver, [
                "//input[@name='job_application[first_name]']",
                "//input[@id='first_name']",
                "//input[contains(@name, 'first')]"
            ], self.personal_info.get('first_name', ''))
            
            # Last Name
            self._fill_field(driver, [
                "//input[@name='job_application[last_name]']",
                "//input[@id='last_name']",
                "//input[contains(@name, 'last')]"
            ], self.personal_info.get('last_name', ''))
            
            # Email
            self._fill_field(driver, [
                "//input[@name='job_application[email]']",
                "//input[@id='email']",
                "//input[@type='email']"
            ], self.personal_info.get('email', ''))
            
            # Phone
            self._fill_field(driver, [
                "//input[@name='job_application[phone]']",
                "//input[@id='phone']",
                "//input[@type='tel']"
            ], self.personal_info.get('phone', ''))
            
            # Location/Address
            address = self.personal_info.get('address', {})
            location = f"{address.get('city', '')}, {address.get('state', '')}"
            self._fill_field(driver, [
                "//input[@name='job_application[location]']",
                "//input[contains(@name, 'location')]",
                "//input[contains(@name, 'city')]"
            ], location)
            
            # LinkedIn
            self._fill_field(driver, [
                "//input[contains(@name, 'linkedin')]",
                "//input[contains(@placeholder, 'LinkedIn')]"
            ], self.personal_info.get('linkedin_url', ''))
            
            # GitHub
            self._fill_field(driver, [
                "//input[contains(@name, 'github')]",
                "//input[contains(@placeholder, 'GitHub')]"
            ], self.personal_info.get('github_url', ''))
            
            # Portfolio/Website
            self._fill_field(driver, [
                "//input[contains(@name, 'website')]",
                "//input[contains(@name, 'portfolio')]",
                "//input[contains(@placeholder, 'Website')]"
            ], self.personal_info.get('portfolio_url', ''))
            
        except Exception as e:
            logger.error(f"Error filling basic info: {str(e)}")
    
    def _fill_field(self, driver, selectors: list, value: str):
        """Helper to fill a form field"""
        if not value:
            return
        
        for selector in selectors:
            try:
                field = driver.find_element(By.XPATH, selector)
                if field.is_displayed():
                    field.clear()
                    field.send_keys(value)
                    logger.debug(f"Filled field: {selector[:30]}...")
                    return
            except:
                continue
    
    def _upload_resume(self, driver):
        """Upload resume to the application"""
        try:
            resume_path = self.documents.get('resume_path', '')
            if not resume_path or not Path(resume_path).exists():
                logger.warning("Resume file not found")
                return
            
            # Find file input
            file_inputs = driver.find_elements(By.XPATH, "//input[@type='file']")
            
            for file_input in file_inputs:
                try:
                    # Check if this is the resume input
                    parent = file_input.find_element(By.XPATH, "./..")
                    parent_text = parent.text.lower()
                    
                    if 'resume' in parent_text or 'cv' in parent_text:
                        # Send file path to input
                        file_input.send_keys(str(Path(resume_path).absolute()))
                        logger.debug("Resume uploaded")
                        time.sleep(2)
                        return
                except:
                    continue
            
            # If no specific resume input found, use first file input
            if file_inputs:
                file_inputs[0].send_keys(str(Path(resume_path).absolute()))
                logger.debug("Resume uploaded to first file input")
                
        except Exception as e:
            logger.error(f"Error uploading resume: {str(e)}")
    
    def _fill_custom_questions(self, driver, job: Dict):
        """Fill custom application questions"""
        try:
            # Find all text areas and text inputs that might be custom questions
            textareas = driver.find_elements(By.TAG_NAME, "textarea")
            
            for textarea in textareas:
                try:
                    # Get question text
                    parent = textarea.find_element(By.XPATH, "./ancestor::div[contains(@class, 'field')]")
                    question_text = parent.text.lower()
                    
                    # Skip if already filled
                    if textarea.get_attribute('value'):
                        continue
                    
                    # Generate appropriate response
                    response = self._generate_response(question_text, job)
                    if response:
                        textarea.clear()
                        textarea.send_keys(response)
                        logger.debug(f"Filled custom question: {question_text[:50]}...")
                        
                except Exception as e:
                    logger.debug(f"Error processing textarea: {str(e)}")
            
            # Handle select dropdowns
            self._handle_dropdowns(driver)
            
            # Handle radio buttons and checkboxes
            self._handle_radio_checkboxes(driver)
            
        except Exception as e:
            logger.error(f"Error filling custom questions: {str(e)}")
    
    def _generate_response(self, question: str, job: Dict) -> str:
        """Generate response for a question"""
        question_lower = question.lower()
        
        # Work authorization
        if 'authorized' in question_lower or 'work in' in question_lower:
            return self.security.get('work_authorization', 'Yes')
        
        # Sponsorship
        if 'sponsorship' in question_lower or 'visa' in question_lower:
            return "No" if not self.security.get('require_sponsorship', False) else "Yes"
        
        # Start date
        if 'start' in question_lower and 'date' in question_lower:
            return self.security.get('available_start_date', 'Immediately')
        
        # Salary expectations
        if 'salary' in question_lower or 'compensation' in question_lower:
            return self.security.get('expected_salary', 'Negotiable')
        
        # Why interested
        if 'why' in question_lower and ('interested' in question_lower or 'join' in question_lower):
            return f"I am excited about the {job['title']} position at {job['company']} because it aligns perfectly with my skills and career goals. I am particularly interested in contributing to innovative projects and growing my expertise in this field."
        
        # Years of experience
        if 'years' in question_lower and 'experience' in question_lower:
            return "1-2 years"
        
        # Education
        if 'degree' in question_lower or 'education' in question_lower:
            education = self.config.get('education', [{}])[0]
            return f"{education.get('degree', 'Bachelor')} in {education.get('major', 'Computer Science')}"
        
        # Use AI assistant if available
        if self.ai_assistant:
            try:
                return self.ai_assistant.generate_answer(question, job, self.config)
            except:
                pass
        
        # Default response
        return ""
    
    def _handle_dropdowns(self, driver):
        """Handle select dropdown fields"""
        try:
            selects = driver.find_elements(By.TAG_NAME, "select")
            
            for select_elem in selects:
                try:
                    select = Select(select_elem)
                    parent = select_elem.find_element(By.XPATH, "./ancestor::div[contains(@class, 'field')]")
                    label_text = parent.text.lower()
                    
                    # Skip if already selected
                    if select.first_selected_option.text != "Select..." and select.first_selected_option.text != "":
                        continue
                    
                    # Handle common dropdowns
                    if 'hear about' in label_text or 'source' in label_text:
                        self._select_option_containing(select, ['LinkedIn', 'Online', 'Job Board', 'Other'])
                    elif 'gender' in label_text:
                        self._select_option_containing(select, [self.diversity.get('gender', 'Prefer not to say')])
                    elif 'race' in label_text or 'ethnicity' in label_text:
                        self._select_option_containing(select, [self.diversity.get('ethnicity', 'Prefer not to say')])
                    elif 'veteran' in label_text:
                        self._select_option_containing(select, [self.diversity.get('veteran_status', 'I am not a protected veteran')])
                    elif 'disability' in label_text:
                        self._select_option_containing(select, [self.diversity.get('disability_status', 'No')])
                    
                except Exception as e:
                    logger.debug(f"Error handling dropdown: {str(e)}")
                    
        except Exception as e:
            logger.error(f"Error handling dropdowns: {str(e)}")
    
    def _select_option_containing(self, select: Select, options: list):
        """Select an option that contains one of the given strings"""
        all_options = [option.text for option in select.options]
        
        for desired in options:
            for option in all_options:
                if desired.lower() in option.lower():
                    select.select_by_visible_text(option)
                    return
        
        # If no match, select first non-empty option
        if len(all_options) > 1:
            select.select_by_index(1)
    
    def _handle_radio_checkboxes(self, driver):
        """Handle radio buttons and checkboxes"""
        try:
            # Handle radio buttons for work authorization
            radios = driver.find_elements(By.XPATH, "//input[@type='radio']")
            
            for radio in radios:
                try:
                    parent = radio.find_element(By.XPATH, "./ancestor::div[contains(@class, 'field')]")
                    question = parent.text.lower()
                    label = radio.find_element(By.XPATH, "./following-sibling::label").text.lower()
                    
                    # Work authorization
                    if 'authorized' in question and 'yes' in label:
                        if not radio.is_selected():
                            radio.click()
                    
                    # Sponsorship
                    if 'sponsorship' in question:
                        need_sponsorship = self.security.get('require_sponsorship', False)
                        if (need_sponsorship and 'yes' in label) or (not need_sponsorship and 'no' in label):
                            if not radio.is_selected():
                                radio.click()
                    
                except:
                    continue
            
            # Handle checkboxes for agreement
            checkboxes = driver.find_elements(By.XPATH, "//input[@type='checkbox']")
            
            for checkbox in checkboxes:
                try:
                    parent = checkbox.find_element(By.XPATH, "./ancestor::div[contains(@class, 'field')]")
                    text = parent.text.lower()
                    
                    if 'agree' in text or 'acknowledge' in text or 'confirm' in text:
                        if not checkbox.is_selected():
                            checkbox.click()
                            
                except:
                    continue
                    
        except Exception as e:
            logger.error(f"Error handling radio/checkboxes: {str(e)}")
    
    def _fill_demographic_info(self, driver):
        """Fill demographic/EEOC information"""
        try:
            # This is usually in a separate section
            # Look for EEOC or demographic section
            sections = driver.find_elements(By.XPATH, "//div[contains(@class, 'demographic') or contains(text(), 'EEOC')]")
            
            if not sections:
                return
            
            # The implementation for demographic info is handled by dropdowns and radio buttons above
            logger.debug("Demographic section processed")
            
        except Exception as e:
            logger.debug(f"Error filling demographic info: {str(e)}")
    
    def _submit_application(self, driver) -> bool:
        """Submit the application"""
        try:
            # Find submit button
            submit_selectors = [
                "//button[contains(text(), 'Submit Application')]",
                "//button[contains(text(), 'Submit')]",
                "//input[@type='submit']",
                "//button[@type='submit']",
                "//button[contains(@class, 'submit')]"
            ]
            
            for selector in submit_selectors:
                try:
                    button = driver.find_element(By.XPATH, selector)
                    if button.is_displayed() and button.is_enabled():
                        driver.execute_script("arguments[0].scrollIntoView(true);", button)
                        time.sleep(1)
                        
                        # Click submit
                        button.click()
                        logger.debug("Clicked submit button")
                        
                        # Wait for confirmation
                        time.sleep(5)
                        
                        # Check for success indicators
                        success_indicators = [
                            "//div[contains(text(), 'Thank you')]",
                            "//div[contains(text(), 'Application submitted')]",
                            "//div[contains(text(), 'successfully')]",
                            "//h1[contains(text(), 'Thank')]"
                        ]
                        
                        for indicator in success_indicators:
                            try:
                                element = driver.find_element(By.XPATH, indicator)
                                if element.is_displayed():
                                    return True
                            except:
                                continue
                        
                        # If no clear success indicator, assume success if no error
                        return True
                        
                except:
                    continue
            
            logger.warning("Could not find submit button")
            return False
            
        except Exception as e:
            logger.error(f"Error submitting application: {str(e)}")
            return False
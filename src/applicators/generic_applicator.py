"""
Generic Applicator
Handles job applications on various/unknown platforms
"""

import time
import random
from typing import Dict
from pathlib import Path
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
from loguru import logger


class GenericApplicator:
    """Generic applicator for unknown or various job platforms"""
    
    def __init__(self, config: Dict, ai_assistant=None):
        self.config = config
        self.ai_assistant = ai_assistant
        self.personal_info = config.get('personal', {})
        self.documents = config.get('documents', {})
        
    def apply(self, driver, job: Dict) -> bool:
        """Apply to a job using generic pattern matching"""
        try:
            logger.info(f"Applying via generic method to: {job['title']}")
            
            # Look for apply button
            if not self._find_and_click_apply(driver):
                return False
            
            time.sleep(random.uniform(3, 5))
            
            # Fill any forms found
            self._fill_generic_form(driver)
            
            # Try to submit
            return self._submit_form(driver)
            
        except Exception as e:
            logger.error(f"Error in generic application: {str(e)}")
            return False
    
    def _find_and_click_apply(self, driver) -> bool:
        """Find and click apply button using various patterns"""
        apply_patterns = [
            "//a[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'apply')]",
            "//button[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'apply')]",
            "//a[contains(@class, 'apply')]",
            "//button[contains(@class, 'apply')]",
            "//input[@type='submit' and contains(@value, 'Apply')]"
        ]
        
        for pattern in apply_patterns:
            try:
                elements = driver.find_elements(By.XPATH, pattern)
                for element in elements:
                    if element.is_displayed() and element.is_enabled():
                        driver.execute_script("arguments[0].scrollIntoView(true);", element)
                        time.sleep(1)
                        element.click()
                        logger.debug("Found and clicked apply button")
                        return True
            except:
                continue
        
        logger.warning("Could not find apply button")
        return False
    
    def _fill_generic_form(self, driver):
        """Fill form fields using generic patterns"""
        try:
            # Fill text inputs
            self._fill_text_inputs(driver)
            
            # Upload files
            self._upload_files(driver)
            
            # Handle select dropdowns
            self._handle_selects(driver)
            
            # Handle checkboxes
            self._handle_checkboxes(driver)
            
        except Exception as e:
            logger.error(f"Error filling generic form: {str(e)}")
    
    def _fill_text_inputs(self, driver):
        """Fill text input fields"""
        inputs = driver.find_elements(By.XPATH, "//input[@type='text' or @type='email' or @type='tel']")
        
        for input_field in inputs:
            try:
                if not input_field.is_displayed() or input_field.get_attribute('value'):
                    continue
                
                name = input_field.get_attribute('name') or ''
                placeholder = input_field.get_attribute('placeholder') or ''
                label = self._get_field_label(driver, input_field)
                
                # Determine what to fill based on field attributes
                field_info = (name + placeholder + label).lower()
                
                if 'first' in field_info and 'name' in field_info:
                    input_field.send_keys(self.personal_info.get('first_name', ''))
                elif 'last' in field_info and 'name' in field_info:
                    input_field.send_keys(self.personal_info.get('last_name', ''))
                elif 'email' in field_info:
                    input_field.send_keys(self.personal_info.get('email', ''))
                elif 'phone' in field_info or 'tel' in field_info:
                    input_field.send_keys(self.personal_info.get('phone', ''))
                elif 'linkedin' in field_info:
                    input_field.send_keys(self.personal_info.get('linkedin_url', ''))
                elif 'github' in field_info:
                    input_field.send_keys(self.personal_info.get('github_url', ''))
                    
            except Exception as e:
                logger.debug(f"Error filling input: {str(e)}")
    
    def _get_field_label(self, driver, field) -> str:
        """Get label text for a field"""
        try:
            # Try to find associated label
            field_id = field.get_attribute('id')
            if field_id:
                label = driver.find_element(By.XPATH, f"//label[@for='{field_id}']")
                return label.text
        except:
            pass
        
        try:
            # Try parent element
            parent = field.find_element(By.XPATH, "./..")
            return parent.text
        except:
            return ""
    
    def _upload_files(self, driver):
        """Upload resume and other files"""
        try:
            file_inputs = driver.find_elements(By.XPATH, "//input[@type='file']")
            resume_path = self.documents.get('resume_path', '')
            
            if not resume_path or not Path(resume_path).exists():
                return
            
            for file_input in file_inputs:
                if file_input.is_displayed():
                    file_input.send_keys(str(Path(resume_path).absolute()))
                    logger.debug("Uploaded file")
                    break
                    
        except Exception as e:
            logger.debug(f"Error uploading files: {str(e)}")
    
    def _handle_selects(self, driver):
        """Handle select dropdowns"""
        try:
            from selenium.webdriver.support.ui import Select
            
            selects = driver.find_elements(By.TAG_NAME, "select")
            
            for select_elem in selects:
                try:
                    if not select_elem.is_displayed():
                        continue
                    
                    select = Select(select_elem)
                    
                    # If it's not already selected, select first non-empty option
                    if select.first_selected_option.text in ["", "Select...", "Choose..."]:
                        if len(select.options) > 1:
                            select.select_by_index(1)
                            
                except:
                    continue
                    
        except Exception as e:
            logger.debug(f"Error handling selects: {str(e)}")
    
    def _handle_checkboxes(self, driver):
        """Check required checkboxes"""
        try:
            checkboxes = driver.find_elements(By.XPATH, "//input[@type='checkbox']")
            
            for checkbox in checkboxes:
                try:
                    if not checkbox.is_displayed() or checkbox.is_selected():
                        continue
                    
                    label = self._get_field_label(driver, checkbox).lower()
                    
                    # Check boxes that seem required
                    if any(word in label for word in ['agree', 'confirm', 'acknowledge', 'accept']):
                        checkbox.click()
                        
                except:
                    continue
                    
        except Exception as e:
            logger.debug(f"Error handling checkboxes: {str(e)}")
    
    def _submit_form(self, driver) -> bool:
        """Submit the form"""
        try:
            submit_patterns = [
                "//button[@type='submit']",
                "//input[@type='submit']",
                "//button[contains(text(), 'Submit')]",
                "//button[contains(text(), 'Send')]",
                "//button[contains(text(), 'Apply')]"
            ]
            
            for pattern in submit_patterns:
                try:
                    button = driver.find_element(By.XPATH, pattern)
                    if button.is_displayed() and button.is_enabled():
                        driver.execute_script("arguments[0].scrollIntoView(true);", button)
                        time.sleep(1)
                        button.click()
                        logger.debug("Clicked submit button")
                        
                        # Wait and check for success
                        time.sleep(5)
                        return self._check_success(driver)
                except:
                    continue
            
            return False
            
        except Exception as e:
            logger.error(f"Error submitting form: {str(e)}")
            return False
    
    def _check_success(self, driver) -> bool:
        """Check if application was successful"""
        try:
            success_indicators = [
                "thank you",
                "application received",
                "successfully submitted",
                "we'll be in touch",
                "next steps"
            ]
            
            page_text = driver.find_element(By.TAG_NAME, "body").text.lower()
            
            for indicator in success_indicators:
                if indicator in page_text:
                    return True
            
            # Check URL change
            if 'success' in driver.current_url.lower() or 'thank' in driver.current_url.lower():
                return True
            
            # If no clear indicator, assume success if no error
            error_indicators = ["error", "failed", "problem", "issue"]
            for error in error_indicators:
                if error in page_text:
                    return False
            
            return True
            
        except:
            return True  # Assume success if can't determine
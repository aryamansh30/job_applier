"""
Database Manager
Handles storing and retrieving job application data
"""

import sqlite3
from datetime import datetime
from typing import Dict, List, Optional
from pathlib import Path
import json
from loguru import logger


class DatabaseManager:
    """Manages the SQLite database for job applications"""
    
    def __init__(self, db_path: str = 'job_applications.db'):
        self.db_path = Path(db_path)
        self.conn = None
        self.cursor = None
        self.connect()
    
    def connect(self):
        """Connect to the database"""
        try:
            self.conn = sqlite3.connect(str(self.db_path))
            self.conn.row_factory = sqlite3.Row
            self.cursor = self.conn.cursor()
            logger.debug(f"Connected to database: {self.db_path}")
        except Exception as e:
            logger.error(f"Failed to connect to database: {str(e)}")
            raise
    
    def initialize(self):
        """Create tables if they don't exist"""
        try:
            # Applications table
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_title TEXT NOT NULL,
                    company TEXT NOT NULL,
                    url TEXT UNIQUE NOT NULL,
                    location TEXT,
                    description TEXT,
                    applied_at TIMESTAMP,
                    status TEXT,
                    session_id TEXT,
                    notes TEXT,
                    response TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Sessions table
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT UNIQUE NOT NULL,
                    started_at TIMESTAMP,
                    ended_at TIMESTAMP,
                    total_applications INTEGER DEFAULT 0,
                    successful_applications INTEGER DEFAULT 0,
                    failed_applications INTEGER DEFAULT 0,
                    config JSON,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Companies table
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS companies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    website TEXT,
                    ats_system TEXT,
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create indexes
            self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_applications_url ON applications(url)')
            self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_applications_company ON applications(company)')
            self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status)')
            self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_applications_session ON applications(session_id)')
            
            self.conn.commit()
            logger.info("Database initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize database: {str(e)}")
            raise
    
    def save_application(self, application: Dict) -> int:
        """Save a job application to the database"""
        try:
            # Check if application already exists
            existing = self.cursor.execute(
                'SELECT id FROM applications WHERE url = ?',
                (application['url'],)
            ).fetchone()
            
            if existing:
                # Update existing application
                self.cursor.execute('''
                    UPDATE applications 
                    SET status = ?, updated_at = CURRENT_TIMESTAMP, notes = ?
                    WHERE url = ?
                ''', (
                    application.get('status', 'updated'),
                    application.get('notes', ''),
                    application['url']
                ))
                application_id = existing['id']
                logger.debug(f"Updated existing application: {application_id}")
            else:
                # Insert new application
                self.cursor.execute('''
                    INSERT INTO applications (
                        job_title, company, url, location, description,
                        applied_at, status, session_id, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    application.get('job_title', ''),
                    application.get('company', ''),
                    application.get('url', ''),
                    application.get('location', ''),
                    application.get('description', ''),
                    application.get('applied_at', datetime.now().isoformat()),
                    application.get('status', 'applied'),
                    application.get('session_id', ''),
                    application.get('notes', '')
                ))
                application_id = self.cursor.lastrowid
                logger.debug(f"Saved new application: {application_id}")
            
            self.conn.commit()
            
            # Update session statistics
            self._update_session_stats(application.get('session_id'), application.get('status'))
            
            return application_id
            
        except Exception as e:
            logger.error(f"Failed to save application: {str(e)}")
            self.conn.rollback()
            return -1
    
    def is_applied(self, url: str) -> bool:
        """Check if already applied to a job"""
        try:
            result = self.cursor.execute(
                'SELECT id, status FROM applications WHERE url = ?',
                (url,)
            ).fetchone()
            
            if result and result['status'] in ['applied', 'successful']:
                return True
            return False
            
        except Exception as e:
            logger.error(f"Failed to check application status: {str(e)}")
            return False
    
    def get_applications(self, session_id: Optional[str] = None, 
                        status: Optional[str] = None) -> List[Dict]:
        """Get applications with optional filters"""
        try:
            query = 'SELECT * FROM applications WHERE 1=1'
            params = []
            
            if session_id:
                query += ' AND session_id = ?'
                params.append(session_id)
            
            if status:
                query += ' AND status = ?'
                params.append(status)
            
            query += ' ORDER BY created_at DESC'
            
            results = self.cursor.execute(query, params).fetchall()
            return [dict(row) for row in results]
            
        except Exception as e:
            logger.error(f"Failed to get applications: {str(e)}")
            return []
    
    def get_statistics(self, session_id: Optional[str] = None) -> Dict:
        """Get application statistics"""
        try:
            stats = {}
            
            if session_id:
                # Session-specific stats
                result = self.cursor.execute('''
                    SELECT 
                        COUNT(*) as total,
                        SUM(CASE WHEN status IN ('applied', 'successful') THEN 1 ELSE 0 END) as successful,
                        SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed
                    FROM applications
                    WHERE session_id = ?
                ''', (session_id,)).fetchone()
            else:
                # Overall stats
                result = self.cursor.execute('''
                    SELECT 
                        COUNT(*) as total,
                        SUM(CASE WHEN status IN ('applied', 'successful') THEN 1 ELSE 0 END) as successful,
                        SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed
                    FROM applications
                ''').fetchone()
            
            stats['total'] = result['total'] or 0
            stats['successful'] = result['successful'] or 0
            stats['failed'] = result['failed'] or 0
            
            # Get company breakdown
            companies = self.cursor.execute('''
                SELECT company, COUNT(*) as count
                FROM applications
                GROUP BY company
                ORDER BY count DESC
                LIMIT 10
            ''').fetchall()
            
            stats['top_companies'] = [dict(row) for row in companies]
            
            return stats
            
        except Exception as e:
            logger.error(f"Failed to get statistics: {str(e)}")
            return {}
    
    def save_session(self, session_id: str, config: Dict) -> None:
        """Save a new session"""
        try:
            self.cursor.execute('''
                INSERT INTO sessions (session_id, started_at, config)
                VALUES (?, ?, ?)
            ''', (
                session_id,
                datetime.now().isoformat(),
                json.dumps(config)
            ))
            self.conn.commit()
            logger.debug(f"Saved session: {session_id}")
            
        except Exception as e:
            logger.error(f"Failed to save session: {str(e)}")
    
    def update_session(self, session_id: str, ended: bool = False) -> None:
        """Update session information"""
        try:
            if ended:
                self.cursor.execute('''
                    UPDATE sessions
                    SET ended_at = ?
                    WHERE session_id = ?
                ''', (datetime.now().isoformat(), session_id))
            
            self.conn.commit()
            
        except Exception as e:
            logger.error(f"Failed to update session: {str(e)}")
    
    def _update_session_stats(self, session_id: str, status: str) -> None:
        """Update session statistics"""
        if not session_id:
            return
        
        try:
            field = 'successful_applications' if status in ['applied', 'successful'] else 'failed_applications'
            
            self.cursor.execute(f'''
                UPDATE sessions
                SET {field} = {field} + 1,
                    total_applications = total_applications + 1
                WHERE session_id = ?
            ''', (session_id,))
            
            self.conn.commit()
            
        except Exception as e:
            logger.error(f"Failed to update session stats: {str(e)}")
    
    def get_last_session(self) -> Optional[Dict]:
        """Get the last session information"""
        try:
            result = self.cursor.execute('''
                SELECT * FROM sessions
                ORDER BY created_at DESC
                LIMIT 1
            ''').fetchone()
            
            if result:
                session_data = dict(result)
                # Get application count for this session
                count_result = self.cursor.execute('''
                    SELECT COUNT(*) as count
                    FROM applications
                    WHERE session_id = ?
                ''', (session_data['session_id'],)).fetchone()
                
                session_data['count'] = count_result['count'] if count_result else 0
                return session_data
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to get last session: {str(e)}")
            return None
    
    def save_company(self, company: Dict) -> None:
        """Save company information"""
        try:
            self.cursor.execute('''
                INSERT OR REPLACE INTO companies (name, website, ats_system, notes)
                VALUES (?, ?, ?, ?)
            ''', (
                company.get('name', ''),
                company.get('website', ''),
                company.get('ats_system', ''),
                company.get('notes', '')
            ))
            self.conn.commit()
            
        except Exception as e:
            logger.error(f"Failed to save company: {str(e)}")
    
    def export_to_csv(self, filename: str = 'applications.csv') -> bool:
        """Export applications to CSV file"""
        try:
            import pandas as pd
            
            applications = self.get_applications()
            if not applications:
                logger.warning("No applications to export")
                return False
            
            df = pd.DataFrame(applications)
            df.to_csv(filename, index=False)
            logger.info(f"Exported {len(applications)} applications to {filename}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to export to CSV: {str(e)}")
            return False
    
    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
            logger.debug("Database connection closed")
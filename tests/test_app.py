import unittest
import os
import sqlite3
from flask import session
from app import app
from config import Config
from database import init_db, get_db_connection
from models import Admin, Student, Attendance, SystemSetting, SystemLog

class SystemTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Prepare a temporary test database configuration."""
        cls.test_db_path = os.path.join(Config.BASE_DIR, 'instance', 'test_database.db')
        
        # Override Config paths for testing
        Config.DATABASE_PATH = cls.test_db_path
        Config.DATABASE_URI = f"sqlite:///{cls.test_db_path}"
        
        # Enable testing mode in Flask
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False

    def setUp(self):
        """Initialize database before each test case."""
        # Create a fresh test client for each test case to prevent session leakage
        self.client = app.test_client()
        # Ensure fresh database
        if os.path.exists(self.test_db_path):
            try:
                os.remove(self.test_db_path)
            except PermissionError:
                pass
        init_db()

    def tearDown(self):
        """Clean up database after each test."""
        if os.path.exists(self.test_db_path):
            try:
                os.remove(self.test_db_path)
            except PermissionError:
                pass

    # ==========================================
    # DATABASE & MODEL TESTS
    # ==========================================
    
    def test_database_initialization(self):
        """Verify tables are correctly created and seeded."""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check tables exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row['name'] for row in cursor.fetchall()]
        
        self.assertIn('admins', tables)
        self.assertIn('students', tables)
        self.assertIn('attendance', tables)
        self.assertIn('settings', tables)
        self.assertIn('logs', tables)
        
        # Check seeded admin
        cursor.execute("SELECT * FROM admins WHERE username = 'admin'")
        admin = cursor.fetchone()
        self.assertIsNotNone(admin)
        
        conn.close()

    def test_admin_authentication(self):
        """Test Admin credentials validation."""
        # Valid login
        admin = Admin.verify_login('admin', 'admin123')
        self.assertIsNotNone(admin)
        
        # Invalid login
        admin_bad = Admin.verify_login('admin', 'wrong_pass')
        self.assertIsNone(admin_bad)

    def test_student_crud(self):
        """Test creating, reading, updating, and deleting students."""
        # 1. Create Student
        success = Student.create(
            student_id='STU9999',
            roll_number='TEST-ROLL-99',
            name='Test Student',
            department='Computer Science',
            semester='Semester 4',
            email='test@student.com',
            phone='+123456789',
            photo_path='/static/faces/STU9999_1.jpg'
        )
        self.assertTrue(success)
        
        # 2. Read Student
        student = Student.get_by_id('STU9999')
        self.assertIsNotNone(student)
        self.assertEqual(student['name'], 'Test Student')
        
        # 3. Update Student
        update_success = Student.update(
            student_id='STU9999',
            roll_number='TEST-ROLL-99',
            name='Test Student Updated',
            department='Computer Science',
            semester='Semester 5',
            email='test_updated@student.com',
            phone='+987654321'
        )
        self.assertTrue(update_success)
        student_updated = Student.get_by_id('STU9999')
        self.assertEqual(student_updated['name'], 'Test Student Updated')
        
        # 4. Search and filter
        search_results = Student.search_and_filter(query='Updated')
        self.assertEqual(len(search_results), 1)
        self.assertEqual(search_results[0]['student_id'], 'STU9999')
        
        # 5. Delete Student
        delete_success = Student.delete('STU9999')
        self.assertTrue(delete_success)
        self.assertIsNone(Student.get_by_id('STU9999'))

    def test_attendance_logging(self):
        """Test logging, duplicates prevention, and auto-absent marks."""
        # Create student first
        Student.create(
            student_id='STU1111',
            roll_number='TEST-ROLL-11',
            name='Logger Student',
            department='Information Tech',
            semester='Semester 2',
            email='logger@student.com',
            phone='000000',
            photo_path='/static/faces/STU1111_1.jpg'
        )
        
        # 1. Log attendance (Present)
        success, msg = Attendance.log_attendance('STU1111', status='Present')
        self.assertTrue(success)
        self.assertEqual(msg, 'Marked Present')
        
        # 2. Check duplicate block
        success_dup, msg_dup = Attendance.log_attendance('STU1111', status='Present')
        self.assertFalse(success_dup)
        self.assertIn('Already marked', msg_dup)
        
        # 3. Today stats
        stats = Attendance.get_today_stats()
        self.assertEqual(stats['total_students'], 1)
        self.assertEqual(stats['present'], 1)
        self.assertEqual(stats['absent'], 0)

    # ==========================================
    # ROUTE TESTS (FLASK CLIENT)
    # ==========================================

    def test_public_routes(self):
        """Verify landing page and login page load without auth."""
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'AI-Powered', response.data)
        
        response_login = self.client.get('/login')
        self.assertEqual(response_login.status_code, 200)
        self.assertIn(b'Sign In', response_login.data)

    def test_protected_routes_redirect(self):
        """Protected routes must redirect unauthenticated clients to login."""
        protected_urls = ['/dashboard', '/students', '/attendance', '/reports', '/settings']
        for url in protected_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn('/login', response.headers['Location'])

    def test_authenticated_dashboard_access(self):
        """Admins must be able to log in and access the dashboard."""
        # Perform Login POST request
        response = self.client.post('/login', data={
            'username': 'admin',
            'password': 'admin123'
        }, follow_redirects=True)
        
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Management Dashboard', response.data)

if __name__ == '__main__':
    unittest.main()

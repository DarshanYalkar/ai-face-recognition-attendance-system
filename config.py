import os
import datetime

class Config:
    # Base directory
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    
    # Flask configuration
    SECRET_KEY = os.environ.get('SECRET_KEY', 'ai-face-recognition-attendance-secret-key')
    DEBUG = True
    
    # Session configuration (7 days persistent session lifetime)
    PERMANENT_SESSION_LIFETIME = datetime.timedelta(days=7)
    SESSION_REFRESH_EACH_REQUEST = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # Database
    DATABASE_PATH = os.path.join(BASE_DIR, 'instance', 'database.db')
    DATABASE_URI = f"sqlite:///{DATABASE_PATH}"
    
    # Upload and static directories
    STATIC_DIR = os.path.join(BASE_DIR, 'static')
    FACES_DIR = os.path.join(STATIC_DIR, 'faces')
    UPLOADS_DIR = os.path.join(STATIC_DIR, 'uploads')
    EXPORTS_DIR = os.path.join(BASE_DIR, 'exports')
    LOGS_DIR = os.path.join(BASE_DIR, 'logs')
    
    # Face Recognition Config defaults
    DEFAULT_RECOGNITION_THRESHOLD = 60.0  # Percentage confidence threshold for LBPH
    DEFAULT_DLIB_TOLERANCE = 0.6  # Default tolerance for face_recognition library
    DEFAULT_CAMERA_INDEX = 0
    DEFAULT_START_TIME = "09:00"
    DEFAULT_END_TIME = "17:00"
    DEFAULT_LATE_TIME = "09:30"

# Create directories if they do not exist
for path in [
    os.path.join(Config.BASE_DIR, 'instance'),
    Config.FACES_DIR,
    Config.UPLOADS_DIR,
    Config.EXPORTS_DIR,
    Config.LOGS_DIR
]:
    os.makedirs(path, exist_ok=True)

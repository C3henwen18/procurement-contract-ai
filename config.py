import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))

class Config:
    AI_API_TYPE = os.getenv('AI_API_TYPE', 'openai')
    AI_API_KEY = os.getenv('AI_API_KEY', '')
    AI_API_BASE = os.getenv('AI_API_BASE', 'https://api.deepseek.com')
    AI_MODEL = os.getenv('AI_MODEL', 'deepseek-chat')
    FLASK_PORT = int(os.getenv('FLASK_PORT', 5050))
    FLASK_DEBUG = os.getenv('FLASK_DEBUG', 'true').lower() == 'true'
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
    REVIEWS_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reviews')
    OUTPUTS_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'outputs')
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB max upload
    ALLOWED_EXTENSIONS = {'pdf', 'docx', 'doc', 'txt'}

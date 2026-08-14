"""
Configuration Module for Lionix Portal.
Loads environment variables from a .env file and defines config parameters.
"""
import os
import secrets
from dotenv import load_dotenv

_env_path = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
load_dotenv(dotenv_path=_env_path)

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///lionix.db")
    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "")
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads', 'resumes')
    PORT = int(os.getenv("PORT", 5000))
    SMTP_EMAIL = os.getenv("SMTP_EMAIL", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT_NUM = int(os.getenv("SMTP_PORT", 587))
    APP_BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:5000")

def safe_error(message="An internal error occurred"):
    return {"error": message}

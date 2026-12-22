import os

from dotenv import load_dotenv

# Load settings and API keys from .env in the plant_reminder folder
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

# Keep debug mode off for production safety
DEBUG = False

# Secret key used by Flask for sessions and flash messages
SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-secret-key")

# Temporary SQLite database so the app runs without MySQL installed
SQLALCHEMY_DATABASE_URI = os.environ.get(
    "DATABASE_URL",
    "sqlite:///plant_reminder.db",
)
# MySQL URL (uncomment and replace above when MySQL Server is installed):
# SQLALCHEMY_DATABASE_URI = "mysql+pymysql://root:password@localhost/plant_reminder"

# Turn off extra modification tracking to save memory
SQLALCHEMY_TRACK_MODIFICATIONS = False

# Folder for Growth Diary uploaded photos (max 5 MB per file)
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
MAX_CONTENT_LENGTH = 5 * 1024 * 1024

# Gmail SMTP settings for sending daily reminder emails
MAIL_SERVER = "smtp.gmail.com"
MAIL_PORT = 587
MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")

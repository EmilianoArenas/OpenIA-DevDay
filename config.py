import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "cuentaclara-hackathon-dev-key")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "sqlite:///cuentaclara.db"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    TEMPLATES_AUTO_RELOAD = True

    # Gemini API (Red de Agentes IA)
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    # Integración CoDi vía API gratuita de pey
    PEY_MODE = os.getenv("PEY_MODE", "hybrid")
    PEY_API_KEY = os.getenv("PEY_API_KEY", "")
    PEY_BASE_URL = os.getenv("PEY_BASE_URL", "https://api.pey.mx/v1")
    PEY_WEBHOOK_SECRET = os.getenv("PEY_WEBHOOK_SECRET", "")

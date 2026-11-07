import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)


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
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    # Integración CoDi vía API oficial de pey (https://docs.pey.mx)
    # PEY_BASE_URL: https://api.pey.mx (producción) o https://api.dev.pey.mx (pruebas dev)
    PEY_MODE = os.getenv("PEY_MODE", "hybrid")
    PEY_API_KEY = os.getenv("PEY_API_KEY", "")
    PEY_BASE_URL = os.getenv("PEY_BASE_URL", "https://api.pey.mx")
    PEY_BANK_ACCOUNT_ID = os.getenv("PEY_BANK_ACCOUNT_ID", "")
    PEY_WEBHOOK_SECRET = os.getenv("PEY_WEBHOOK_SECRET", "")

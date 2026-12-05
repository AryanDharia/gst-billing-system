import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base configuration."""
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-gst-billing-app-2026-safe-random")

    raw_db_url = os.environ.get("DATABASE_URL", f"sqlite:///{BASE_DIR / 'gst_billing.db'}")
    if raw_db_url and raw_db_url.startswith("postgres://"):
        raw_db_url = raw_db_url.replace("postgres://", "postgresql://", 1)
    SQLALCHEMY_DATABASE_URI = raw_db_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    WTF_CSRF_ENABLED = True

    # Business / Seller Default Details
    SELLER_NAME = os.environ.get("SELLER_NAME", "Your Business Name")
    SELLER_GSTIN = os.environ.get("SELLER_GSTIN", "")
    SELLER_STATE = os.environ.get("SELLER_STATE", "Maharashtra")
    SELLER_ADDRESS = os.environ.get("SELLER_ADDRESS", "")
    SELLER_PHONE = os.environ.get("SELLER_PHONE", "")
    SELLER_EMAIL = os.environ.get("SELLER_EMAIL", "")


class DevelopmentConfig(Config):
    """Development configuration."""
    DEBUG = True


class TestingConfig(Config):
    """Testing configuration."""
    TESTING = True
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False


class ProductionConfig(Config):
    """Production configuration."""
    DEBUG = False


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig
}

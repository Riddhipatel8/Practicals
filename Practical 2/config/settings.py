import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    """Base configuration"""
    # Google Gemini API
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-pro")
    
    # Scraping config
    SCRAPE_TIMEOUT = int(os.getenv("SCRAPE_TIMEOUT", "10"))
    MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
    RETRY_DELAY = int(os.getenv("RETRY_DELAY", "2"))
    
    # Data sources
    WEATHER_API_URL = "https://wttr.in"
    CRYPTO_API_URL = "https://api.coingecko.com/api/v3"
    NEWS_API_URL = "https://www.newsgram.com/"
    
    # Cache config
    CACHE_EXPIRY = int(os.getenv("CACHE_EXPIRY", "300"))  # 5 minutes
    
    # Server config
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", "5000"))
    RELOAD = os.getenv("RELOAD", "True").lower() == "true"
    
    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE = os.getenv("LOG_FILE", "logs/agent.log")

class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True

class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False

# Use development config by default
config = DevelopmentConfig()

import time
from config.settings import config
from utils.logger import get_logger

logger = get_logger(__name__)

class Cache:
    """Simple in-memory cache with expiry"""
    
    def __init__(self, expiry=config.CACHE_EXPIRY):
        self.data = {}
        self.expiry = expiry
    
    def get(self, key):
        """Get value from cache if not expired"""
        if key in self.data:
            value, timestamp = self.data[key]
            if time.time() - timestamp < self.expiry:
                logger.info(f"Cache hit for key: {key}")
                return value
            else:
                logger.info(f"Cache expired for key: {key}")
                del self.data[key]
        logger.info(f"Cache miss for key: {key}")
        return None
    
    def set(self, key, value):
        """Set value in cache"""
        self.data[key] = (value, time.time())
        logger.info(f"Cache set for key: {key}")
    
    def clear(self):
        """Clear all cache"""
        self.data.clear()
        logger.info("Cache cleared")
    
    def has(self, key):
        """Check if key exists and not expired"""
        return self.get(key) is not None

cache = Cache()

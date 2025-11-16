import time
from typing import Any, Optional, Dict
from utils.logger import get_logger
from config.settings import config

logger = get_logger(__name__)

class Memory:
    """Memory management for caching data and decisions"""
    
    def __init__(self, expiry: int = config.CACHE_EXPIRY):
        self.storage: Dict[str, tuple] = {}
        self.expiry = expiry
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get data from memory if not expired.
        Returns None if expired or not found.
        """
        if key not in self.storage:
            logger.debug(f"Memory miss: {key}")
            return None
        
        value, timestamp = self.storage[key]
        age = time.time() - timestamp
        
        if age < self.expiry:
            logger.info(f"Memory hit (age: {age:.1f}s): {key}")
            return value
        else:
            logger.info(f"Memory expired (age: {age:.1f}s): {key}")
            del self.storage[key]
            return None
    
    def set(self, key: str, value: Any) -> None:
        """Store data in memory with timestamp"""
        self.storage[key] = (value, time.time())
        logger.info(f"Memory stored: {key}")
    
    def has(self, key: str) -> bool:
        """Check if key exists and is not expired"""
        return self.get(key) is not None
    
    def clear(self) -> None:
        """Clear all memory"""
        self.storage.clear()
        logger.info("Memory cleared")
    
    def cleanup_expired(self) -> None:
        """Remove expired entries"""
        current_time = time.time()
        expired_keys = [
            key for key, (_, timestamp) in self.storage.items()
            if current_time - timestamp >= self.expiry
        ]
        for key in expired_keys:
            del self.storage[key]
        if expired_keys:
            logger.info(f"Cleaned up {len(expired_keys)} expired entries")

# Global memory instance
memory = Memory()

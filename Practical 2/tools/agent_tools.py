from typing import Any
from utils.scraper import WeatherScraper, CryptoScraper, NewsScraper
from utils.parser import DataParser
from utils.cache import cache
from utils.logger import get_logger

logger = get_logger(__name__)

class AgentTools:
    """Tool definitions for the agent"""
    
    @staticmethod
    def get_latest_weather(location: str = "London") -> dict:
        """Get latest weather data for a location"""
        cache_key = f"weather_{location}"
        cached = cache.get(cache_key)
        
        if cached:
            return {'source': 'cache', 'data': cached}
        
        try:
            scraper = WeatherScraper()
            raw_data = scraper.get_weather(location)
            cleaned_data = DataParser.clean_weather_data(raw_data)
            cache.set(cache_key, cleaned_data)
            logger.info(f"Weather data fetched and cached for {location}")
            return {'source': 'live', 'data': cleaned_data}
        except Exception as e:
            logger.error(f"get_latest_weather failed: {str(e)}")
            return {'source': 'error', 'error': str(e)}
    
    @staticmethod
    def get_latest_crypto(cryptos: str = "bitcoin,ethereum") -> dict:
        """Get latest cryptocurrency prices"""
        cache_key = f"crypto_{cryptos}"
        cached = cache.get(cache_key)
        
        if cached:
            return {'source': 'cache', 'data': cached}
        
        try:
            scraper = CryptoScraper()
            raw_data = scraper.get_crypto_prices(cryptos)
            cleaned_data = DataParser.clean_crypto_data(raw_data)
            cache.set(cache_key, cleaned_data)
            logger.info(f"Crypto data fetched and cached for {cryptos}")
            return {'source': 'live', 'data': cleaned_data}
        except Exception as e:
            logger.error(f"get_latest_crypto failed: {str(e)}")
            return {'source': 'error', 'error': str(e)}
    
    @staticmethod
    def get_latest_news(limit: int = 10) -> dict:
        """Get latest news from HackerNews"""
        cache_key = f"news_{limit}"
        cached = cache.get(cache_key)
        
        if cached:
            return {'source': 'cache', 'data': cached}
        
        try:
            scraper = NewsScraper()
            raw_data = scraper.get_hn_top_stories(limit)
            cleaned_data = DataParser.clean_news_data(raw_data)
            cache.set(cache_key, cleaned_data)
            logger.info(f"News data fetched and cached")
            return {'source': 'live', 'data': cleaned_data}
        except Exception as e:
            logger.error(f"get_latest_news failed: {str(e)}")
            return {'source': 'error', 'error': str(e)}
    
    @staticmethod
    def analyze_data(data_type: str, data: Any, question: str = "") -> dict:
        """Analyze scraped data and answer questions"""
        try:
            if data_type == 'weather':
                analysis = AgentTools._analyze_weather(data, question)
            elif data_type == 'crypto':
                analysis = AgentTools._analyze_crypto(data, question)
            elif data_type == 'news':
                analysis = AgentTools._analyze_news(data, question)
            else:
                analysis = f"Analyzed {data_type}: {data}"
            
            logger.info(f"Data analysis completed for {data_type}")
            return {'analysis': analysis}
        except Exception as e:
            logger.error(f"analyze_data failed: {str(e)}")
            return {'error': str(e)}
    
    @staticmethod
    def _analyze_weather(data: dict, question: str) -> str:
        """Analyze weather data"""
        if not data:
            return "No weather data available"
        
        temp = data.get('temperature', 'N/A')
        condition = data.get('condition', 'N/A')
        return f"In {data.get('location', 'Unknown')}: {temp}, {condition}. Humidity: {data.get('humidity', 'N/A')}, Wind: {data.get('wind_speed', 'N/A')}"
    
    @staticmethod
    def _analyze_crypto(data: dict, question: str) -> str:
        """Analyze crypto data"""
        if not data:
            return "No crypto data available"
        
        analysis = "Crypto Market Analysis:\n"
        for crypto, info in data.items():
            analysis += f"{crypto.capitalize()}: {info['price']}, Change (24h): {info['change_24h']}\n"
        return analysis
    
    @staticmethod
    def _analyze_news(data: list, question: str) -> str:
        """Analyze news data"""
        if not data:
            return "No news data available"
        
        analysis = f"Top {len(data)} Stories:\n"
        for i, story in enumerate(data[:5], 1):
            analysis += f"{i}. {story['title']}\n"
        return analysis

# Tool descriptions for LangGraph
TOOLS_DESCRIPTION = {
    'get_latest_weather': 'Fetch real-time weather data for a location. Use when user asks about weather.',
    'get_latest_crypto': 'Fetch real-time cryptocurrency prices. Use when user asks about crypto/bitcoin/ethereum.',
    'get_latest_news': 'Fetch latest tech news from HackerNews. Use when user asks about news/trending.',
    'analyze_data': 'Analyze fetched data and answer user questions about it.'
}

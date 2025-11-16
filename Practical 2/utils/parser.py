import json
from utils.logger import get_logger

logger = get_logger(__name__)

class DataParser:
    """Parse and clean extracted data"""
    
    @staticmethod
    def clean_weather_data(weather_data):
        """Clean weather data"""
        try:
            return {
                'location': weather_data.get('location', 'Unknown'),
                'temperature': f"{weather_data.get('temperature', 0)}°C",
                'condition': weather_data.get('condition', 'Unknown'),
                'humidity': f"{weather_data.get('humidity', 0)}%",
                'wind_speed': f"{weather_data.get('wind_speed', 0)} km/h"
            }
        except Exception as e:
            logger.error(f"Weather data cleaning error: {str(e)}")
            return {}
    
    @staticmethod
    def clean_crypto_data(crypto_data):
        """Clean crypto data"""
        try:
            cleaned = {}
            for crypto, data in crypto_data.items():
                # Handle None values safely
                price = data.get('price') if data else None
                market_cap = data.get('market_cap') if data else None
                change_24h = data.get('change_24h') if data else None
                
                cleaned[crypto] = {
                    'price': f"${price:.2f}" if price and isinstance(price, (int, float)) else "N/A",
                    'market_cap': f"${market_cap:,.0f}" if market_cap and isinstance(market_cap, (int, float)) else 'N/A',
                    'change_24h': f"{change_24h:.2f}%" if change_24h and isinstance(change_24h, (int, float)) else "N/A"
                }
            return cleaned
        except Exception as e:
            logger.error(f"Crypto data cleaning error: {str(e)}")
            return {}
    
    @staticmethod
    def clean_news_data(stories):
        """Clean news data"""
        try:
            return [{
                'title': story.get('title', 'Unknown'),
                'url': story.get('url', '#')
            } for story in stories]
        except Exception as e:
            logger.error(f"News data cleaning error: {str(e)}")
            return []
    
    @staticmethod
    def format_for_llm(data_type, data):
        """Format data for LLM consumption"""
        if data_type == 'weather':
            return DataParser.clean_weather_data(data)
        elif data_type == 'crypto':
            return DataParser.clean_crypto_data(data)
        elif data_type == 'news':
            return DataParser.clean_news_data(data)
        return data

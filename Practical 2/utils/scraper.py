import requests
from bs4 import BeautifulSoup
import time
from config.settings import config
from utils.logger import get_logger

logger = get_logger(__name__)

class ScraperBase:
    """Base scraper with retry logic"""
    
    def __init__(self, timeout=config.SCRAPE_TIMEOUT, max_retries=config.MAX_RETRIES):
        self.timeout = timeout
        self.max_retries = max_retries
        
    def fetch(self, url, headers=None):
        """Fetch URL with retry logic"""
        default_headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        headers = {**default_headers, **(headers or {})}
        
        for attempt in range(self.max_retries):
            try:
                logger.info(f"Fetching {url} (Attempt {attempt + 1}/{self.max_retries})")
                response = requests.get(url, headers=headers, timeout=self.timeout)
                response.raise_for_status()
                
                # Check if response has content
                if not response.text or response.text.strip() == "":
                    raise ValueError("Empty response from server")
                
                logger.info(f"Successfully fetched {url}")
                return response.text
            except requests.RequestException as e:
                logger.warning(f"Attempt {attempt + 1} failed: {str(e)}")
                if attempt < self.max_retries - 1:
                    time.sleep(config.RETRY_DELAY)
                else:
                    logger.error(f"Failed to fetch {url} after {self.max_retries} attempts")
                    raise
    
    def parse_html(self, html):
        """Parse HTML content"""
        try:
            soup = BeautifulSoup(html, 'html.parser')
            return soup
        except Exception as e:
            logger.error(f"HTML parsing error: {str(e)}")
            raise


class WeatherScraper(ScraperBase):
    """Scraper for weather data"""
    
    def get_weather(self, location="London"):
        try:
            # Clean location
            location = location.strip().rstrip('?!.,;:')
            if not location:
                location = "London"
            
            url = f"{config.WEATHER_API_URL}/{location}?format=j1"
            response = requests.get(url, timeout=self.timeout)
            response.raise_for_status()
            
            data = response.json()
            
            if not data or 'current_condition' not in data:
                raise ValueError("Invalid weather data format")
            
            current = data['current_condition'][0]
            return {
                'location': location,
                'temperature': current.get('temp_C', 0),
                'condition': current.get('weatherDesc', [{'value': 'Unknown'}])[0]['value'],
                'humidity': current.get('humidity', 0),
                'wind_speed': current.get('windspeedKmph', 0),
                'timestamp': time.time()
            }
        except Exception as e:
            logger.error(f"Weather scraping error: {str(e)}")
            raise


class CryptoScraper(ScraperBase):
    """Scraper for cryptocurrency data"""
    
    def get_crypto_prices(self, ids="bitcoin,ethereum", vs_currency="usd"):
        try:
            url = f"{config.CRYPTO_API_URL}/simple/price"
            params = {
                'ids': ids,
                'vs_currencies': vs_currency,
                'market_cap': 'true',
                'change_24h': 'true'
            }
            response = requests.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            
            if not data:
                raise ValueError("No crypto data returned")
            
            results = {}
            for crypto, price_data in data.items():
                results[crypto] = {
                    'price': price_data.get(vs_currency),
                    'market_cap': price_data.get(f'{vs_currency}_market_cap'),
                    'change_24h': price_data.get(f'{vs_currency}_24h_change'),
                    'timestamp': time.time()
                }
            return results
        except Exception as e:
            logger.error(f"Crypto scraping error: {str(e)}")
            raise


class NewsScraper(ScraperBase):
    """Scraper for news data"""
    
    def get_hn_top_stories(self, limit=10):
        try:
            url = config.NEWS_API_URL
            html = self.fetch(url)
            soup = self.parse_html(html)
            
            stories = []
            rows = soup.find_all('tr', class_='athing')[:limit]
            
            for row in rows:
                title_cell = row.find('span', class_='titleline')
                if title_cell:
                    title = title_cell.get_text(strip=True)
                    link = title_cell.find('a')
                    url_val = link['href'] if link else '#'
                    stories.append({
                        'title': title,
                        'url': url_val,
                        'timestamp': time.time()
                    })
            
            return stories
        except Exception as e:
            logger.error(f"News scraping error: {str(e)}")
            raise

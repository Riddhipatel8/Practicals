"""AI Agent with tools for data scraping and analysis using Google Gemini."""

import google.generativeai as genai
from tools.agent_tools import AgentTools
from utils.logger import get_logger
from config.settings import config

logger = get_logger(__name__)


class ReactAgent:
    """Simple ReAct Agent using Google Gemini API directly."""
    
    def __init__(self):
        """Initialize the Gemini agent."""
        self.api_key = config.GEMINI_API_KEY
        self.model_name = config.GEMINI_MODEL_NAME
        
        if not self.api_key:
            logger.warning("[WARNING] Gemini API key not set. Agent will run in limited mode.")
            self.model = None
        elif not self.model_name:
            logger.warning("[WARNING] Gemini model name not set. Using default: gemini-pro")
            self.model_name = "gemini-pro"
            self.model = self._init_model()
        else:
            self.model = self._init_model()
    
    def _init_model(self):
        """Initialize Gemini model"""
        try:
            genai.configure(api_key=self.api_key)
            model = genai.GenerativeModel(self.model_name)
            logger.info(f"[SUCCESS] Gemini initialized: {self.model_name}")
            return model
        except Exception as e:
            logger.error(f"[ERROR] Error initializing agent: {str(e)}")
            return None
    
    def _decide_tool(self, query: str) -> str:
        """Decide which tool to use based on query"""
        query_lower = query.lower()
        
        if "weather" in query_lower:
            return "weather"
        elif any(c in query_lower for c in ["bitcoin", "ethereum", "crypto", "btc", "eth", "price"]):
            return "crypto"
        elif any(c in query_lower for c in ["news", "trending", "stories", "hn", "hacker"]):
            return "news"
        return "general"
    
    def _extract_location(self, query: str) -> str:
        """Extract location from query safely"""
        # Remove special characters and extra spaces
        query_clean = query.strip().rstrip('?!.,;:')
        
        location = "London"
        if "in" in query_clean.lower():
            parts = query_clean.lower().split("in")
            if len(parts) > 1:
                location_part = parts[1].strip().rstrip('?!.,;:').split()[0]
                if location_part:
                    location = location_part.capitalize()
        elif "weather" in query_clean.lower():
            words = query_clean.lower().replace("weather", "").strip().rstrip('?!.,;:').split()
            if words:
                location = words[0].capitalize()
        
        # Final cleanup - remove any remaining special chars
        location = ''.join(c for c in location if c.isalnum())
        
        return location if location else "London"
    
    def _fetch_data(self, tool: str, query: str) -> dict:
        """Fetch data using appropriate tool"""
        try:
            if tool == "weather":
                # Extract location safely
                location = self._extract_location(query)
                
                logger.info(f"[WEATHER] Fetching weather for: {location}")
                result = AgentTools.get_latest_weather(location)
                return result
            
            elif tool == "crypto":
                logger.info("[CRYPTO] Fetching crypto prices")
                result = AgentTools.get_latest_crypto()
                return result
            
            elif tool == "news":
                logger.info("[NEWS] Fetching news")
                result = AgentTools.get_latest_news()
                return result
            
            return {"error": "Tool not found"}
        
        except Exception as e:
            logger.error(f"[ERROR] Error fetching data: {str(e)}")
            return {"error": str(e)}
    
    def invoke(self, user_input: str) -> str:
        """
        Process user query using Gemini.
        
        Steps:
        1. Decide which data tool to use
        2. Fetch data (with caching)
        3. Use Gemini to analyze and respond
        
        Args:
            user_input: User's question or request
        
        Returns:
            Agent's response with data
        """
        try:
            logger.info(f"[PROCESS] Processing query: {user_input}")
            
            if not self.model:
                logger.error("[ERROR] Agent not initialized. Gemini API key required.")
                return "Agent not initialized. Please set GEMINI_API_KEY in .env"
            
            # Step 1: Decide which tool to use
            tool = self._decide_tool(user_input)
            logger.info(f"[DECISION] Selected tool: {tool}")
            
            # Step 2: Fetch data if needed
            data_context = ""
            if tool != "general":
                data = self._fetch_data(tool, user_input)
                if data.get("error"):
                    return f"Error fetching data: {data['error']}"
                data_context = str(data)
                logger.info(f"[DATA] Fetched (source: {data.get('source')})")
            
            # Step 3: Use Gemini to analyze and respond
            prompt = f"""You are a helpful AI assistant with real-time data access.

User Query: {user_input}

{f'Data Context: {data_context}' if data_context else ''}

Please provide a helpful, concise response. Include the data source if you used real-time data."""
            
            logger.debug(f"[GEMINI] Sending prompt: {prompt[:100]}...")
            response = self.model.generate_content(prompt)
            
            result = response.text
            logger.info(f"[SUCCESS] Response generated: {result[:100]}...")
            return result
        
        except Exception as e:
            logger.error(f"[ERROR] Error processing query: {str(e)}")
            return f"Error processing query: {str(e)}"


# Global agent instance
agent = ReactAgent()

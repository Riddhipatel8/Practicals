from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from agent.react_agent import agent
from utils.logger import get_logger
from utils.memory import memory
from tools.agent_tools import AgentTools

logger = get_logger(__name__)
router = APIRouter(prefix="/api", tags=["api"])

class QueryRequest(BaseModel):
    """Query request model"""
    query: str

class WeatherRequest(BaseModel):
    """Weather request model"""
    location: str = "London"

@router.post("/query")
async def query(request: QueryRequest):
    """
    Main query endpoint - uses ReAct agent for intelligent routing.
    Agent decides which tools to use and whether to use cache or scrape.
    """
    try:
        if not request.query:
            raise HTTPException(status_code=400, detail="No query provided")
        
        logger.info(f"Query endpoint received: {request.query}")
        response = agent.invoke(request.query)
        
        return {
            "query": request.query,
            "response": response,
            "agent": "ReAct (LangGraph)"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Query endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/weather")
async def weather(request: WeatherRequest):
    """Weather endpoint - direct tool access"""
    try:
        logger.info(f"Weather endpoint: {request.location}")
        result = AgentTools.get_latest_weather(request.location)
        return result
    except Exception as e:
        logger.error(f"Weather endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/crypto")
async def crypto():
    """Crypto endpoint - direct tool access"""
    try:
        logger.info("Crypto endpoint called")
        result = AgentTools.get_latest_crypto()
        return result
    except Exception as e:
        logger.error(f"Crypto endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/news")
async def news():
    """News endpoint - direct tool access"""
    try:
        logger.info("News endpoint called")
        result = AgentTools.get_latest_news()
        return result
    except Exception as e:
        logger.error(f"News endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/cache/clear")
async def clear_cache():
    """Clear all cached data"""
    try:
        memory.clear()
        cache_cleared = len(memory.storage) == 0
        return {
            "message": "Cache cleared successfully",
            "cache_empty": cache_cleared
        }
    except Exception as e:
        logger.error(f"Cache clear error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/cache/status")
async def cache_status():
    """Get cache status"""
    try:
        memory.cleanup_expired()
        return {
            "cached_items": len(memory.storage),
            "expiry_seconds": memory.expiry,
            "items": list(memory.storage.keys())
        }
    except Exception as e:
        logger.error(f"Cache status error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "AI Web Scraper Agent",
        "framework": "FastAPI",
        "llm": "Google Gemini",
        "agent_pattern": "ReAct (LangGraph)"
    }

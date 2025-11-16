from fastapi import FastAPI
from fastapi.responses import FileResponse
from routes.api import router
from config.settings import config
from utils.logger import get_logger
import os

logger = get_logger(__name__)

def create_app():
    """Create and configure FastAPI app"""
    app = FastAPI(
        title="AI Web Scraper Agent",
        description="Real-time data scraping with intelligent reasoning using Google Gemini",
        version="2.0.0",
        docs_url="/docs",
        redoc_url="/redoc"
    )
    
    # Include API routes
    app.include_router(router)
    
    # Serve dashboard
    @app.get("/")
    async def dashboard():
        """Serve dashboard"""
        if os.path.exists("templates/dashboard.html"):
            return FileResponse("templates/dashboard.html")
        return {"message": "Dashboard not available"}
    
    logger.info("[SUCCESS] FastAPI app created successfully")
    return app

app = create_app()

if __name__ == '__main__':
    import uvicorn
    
    logger.info(f"[START] Starting FastAPI server on {config.HOST}:{config.PORT}")
    logger.info(f"[DOCS] API Docs: http://{config.HOST}:{config.PORT}/docs")
    
    uvicorn.run(
        "app:app",
        host=config.HOST,
        port=config.PORT,
        reload=config.RELOAD,
        log_level=config.LOG_LEVEL.lower()
    )

# AI Web Scraper Agent (FastAPI + Google Gemini)

An intelligent AI agent that scrapes real-time website data and answers user questions using LangGraph-based ReAct reasoning and Google's Gemini model.

## Features

✅ **Real-time Data Scraping**
- Weather data (wttr.in)
- Crypto prices (CoinGecko)
- Latest news (HackerNews)

✅ **Google Gemini Integration**
- Smart request routing with ReAct pattern
- Context-aware responses
- Natural language understanding

✅ **FastAPI Backend**
- Async request handling
- Auto-generated API docs
- High performance

✅ **Smart Caching**
- 5-minute TTL cache
- Reduces API calls
- Automatic expiration

✅ **Error Handling**
- 3-attempt retry logic
- 2-second backoff
- Graceful degradation

✅ **Comprehensive Logging**
- Request/response logging
- Error tracking
- Performance metrics

✅ **Web Dashboard**
- Interactive UI
- Real-time updates
- Quick data access

## Tech Stack

- **Backend**: FastAPI + Uvicorn
- **LLM**: Google Generative AI (Gemini)
- **Agent**: LangGraph (ReAct Pattern)
- **Frontend**: HTML5 + Vanilla JavaScript
- **Data Sources**: wttr.in, CoinGecko, HackerNews

## Project Structure

```
├── config/
│   └── settings.py              # Configuration
├── utils/
│   ├── logger.py                # Logging
│   ├── scraper.py               # Web scrapers
│   ├── parser.py                # Data parsing
│   └── memory.py                # Smart caching
├── tools/
│   └── agent_tools.py           # Agent tools
├── agent/
│   └── react_agent.py           # ✅ ReAct Agent (USED)
├── routes/
│   └── api.py                   # FastAPI routes
├── templates/
│   └── dashboard.html           # Web UI
├── app.py                       # FastAPI app
├── requirements.txt             # Dependencies
├── .env                         # Environment
└── README.md                    # Documentation
```

## Quick Start

### 1. Setup

```bash
# Clone/navigate to project
cd "g:\Riddhi-interview\Practical 2 vs code"

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure

Create/update `.env`:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL_NAME=gemini-pro
HOST=0.0.0.0
PORT=5000
RELOAD=True
LOG_LEVEL=INFO
```

Get API key: https://makersuite.google.com/app/apikey

### 3. Run

```bash
python app.py
```

### 4. Access

- **Dashboard**: http://localhost:5000
- **API Docs**: http://localhost:5000/docs
- **ReDoc**: http://localhost:5000/redoc

## Installation

### Prerequisites

- Python 3.8+
- pip package manager

### Step-by-Step

```bash
# 1. Navigate to project
cd "g:\Riddhi-interview\Practical 2 vs code"

# 2. Create virtual environment
python -m venv venv

# 3. Activate virtual environment
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

# 4. Upgrade pip
python -m pip install --upgrade pip

# 5. Install dependencies
pip install -r requirements.txt

# 6. Configure .env with your Gemini API key
# Edit .env file and add: GEMINI_API_KEY=your_key_here
```

## Usage

### Starting the Application

```bash
python app.py
```

Server runs on `http://localhost:5000`

### Web Dashboard

1. Open http://localhost:5000
2. Type your question
3. Click Send or press Enter
4. Get response from Gemini with data source info

### API Endpoints

**Query Endpoint (Main)**
```bash
curl -X POST http://localhost:5000/api/query \
  -H "Content-Type: application/json" \
  -d '{"query": "What is Bitcoin price?"}'
```

**Weather Endpoint**
```bash
curl -X POST http://localhost:5000/api/weather \
  -H "Content-Type: application/json" \
  -d '{"location": "London"}'
```

**Crypto Endpoint**
```bash
curl http://localhost:5000/api/crypto
```

**News Endpoint**
```bash
curl http://localhost:5000/api/news
```

**Cache Status**
```bash
curl http://localhost:5000/api/cache/status
```

**Clear Cache**
```bash
curl -X POST http://localhost:5000/api/cache/clear
```

**Health Check**
```bash
curl http://localhost:5000/api/health
```

## Architecture

### System Architecture

```
┌────────────────────────────────────────────────────────────────────┐
│                            USER INTERFACE                         │
│                       (Web Dashboard / API)                       │
└──────────────────────┬─────────────────────────────────────────────┘
                       │
                       ▼
┌────────────────────────────────────────────────────────────────────┐
│                      FASTAPI APP (app.py)                         │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │               Routes (routes/api.py)                       │  │
│  │ /api/query  /api/weather  /api/crypto  /api/news           │  │
│  └───────────────┬─────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────┘
                       │
                       ▼
┌────────────────────────────────────────────────────────────────────┐
│               LANGGRAPH AGENT (agent/react_agent.py)              │
│  ┌───────────────┐   ┌───────────────┐   ┌───────────────┐        │
│  │   ROUTER      │→──│ TOOL CALLER   │→──│   ANALYZER    │        │
│  │ (Decide tool) │   │ (Run tool)    │   │ (Analyze/LLM) │        │
│  └─────┬─────────┘   └─────┬─────────┘   └─────┬─────────┘        │
│        │  ┌────────────────┘                   │                  │
│        │  │                                    ▼                  │
│        │  │                          ┌─────────────────┐         │
│        │  └──────────────────────────▶│   RESPONDER     │         │
│        │                             │ (Final response) │         │
└────────────────────────────────────────────────────────────────────┘
                 │         │         │
           ┌─────┴────┐ ┌──┴───┐ ┌──┴───┐
           ▼         ▼         ▼
     ┌─────────┐ ┌────────┐ ┌────────┐
     │WEATHER  │ │ CRYPTO │ │  NEWS  │
     │ SCRAPER │ │SCRAPER │ │SCRAPER │
     └────┬────┘ └───┬────┘ └───┬────┘
          │          │          │
          ▼          ▼          ▼
     ┌─────────────────────────────┐
     │ PARSER/CLEANER (Format data)│
     └────────────┬────────────────┘
                 ▼
           ┌─────────────┐
           │   CACHE     │
           │ (5-min TTL) │
           └─────────────┘
```

### Request Flow

```
User Query
   │
   ▼
┌──────────────────────────┐
│ 1. ROUTER NODE           │
│ - Analyze user request   │
│ - Determine tool needed  │
└─────────┬────────────────┘
          │
          ▼
 (If tool needed)
┌──────────────────────────┐
│ 2. TOOL CALLER NODE      │
│ - Check cache first      │
│ - If cache miss, scrape  │
│ - Handle retries/errors  │
└─────────┬────────────────┘
          │
          ▼
┌──────────────────────────┐
│ 3. PARSER/CLEANER NODE   │
│ - Clean and structure    │
└─────────┬────────────────┘
          │
          ▼
┌──────────────────────────┐
│ 4. ANALYZER NODE         │
│ - Analyze/answer via LLM │
└─────────┬────────────────┘
          │
          ▼
┌──────────────────────────┐
│ 5. RESPONDER NODE        │
│ - Format final response  │
└──────────────────────────┘
          │
          ▼
   Return response
```

### Data Scraping and Caching Flow

```
User Request
   │
   ▼
Check Cache
   │
   ├─ Cache Hit ───────┐
   │                  ▼
   └─ Cache Miss ─────►Scraper.fetch()
                      │
               +─ Retry (3x, 2s delay)
               +─ Handle errors
                      │
                  ▼
              Parser.clean_data()
                      │
                  ▼
              Cache.set()  (5 min)
                      │
                  ▼
               Return data
```

**See** `FLOW_DIAGRAM.md` for detailed, visual diagrams and latest flow updates.

### Tool Orchestration

Agent automatically routes requests:

- **Weather Query** → `get_latest_data()` → wttr.in
- **Crypto Query** → `get_latest_data()` → CoinGecko
- **News Query** → `get_latest_data()` → HackerNews
- **Analysis** → `analyze_data()` → Gemini

### Caching Strategy

```
Request → Check Cache (5-min TTL)
  ├─ Hit → Return cached (50ms)
  └─ Miss → Scrape → Parse → Cache → Return (2-5s)
```

## Configuration

Edit `.env` file:

```env
# Google Gemini API
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL_NAME=gemini-pro

# Server
HOST=0.0.0.0
PORT=5000
RELOAD=True

# Scraping
SCRAPE_TIMEOUT=10
MAX_RETRIES=3
RETRY_DELAY=2
CACHE_EXPIRY=300

# Logging
LOG_LEVEL=INFO
LOG_FILE=logs/agent.log
```

## Example Queries

```
- "What's the weather in London?"
- "Tell me Bitcoin and Ethereum prices"
- "Show top news stories"
- "Is it raining in Paris?"
- "How much is crypto down today?"
- "What are trending topics?"
```

## Performance Metrics

| Operation | Time |
|-----------|------|
| Cache Hit | ~50ms |
| Fresh Data | ~2-5s |
| Gemini Analysis | ~500ms |
| Max Wait (3 retries) | ~15s |

## Logging

Logs stored in `logs/agent.log`:

```
2024-01-15 10:30:45 - agent - INFO - 🚀 Processing query: What's the weather?
2024-01-15 10:30:45 - agent - INFO - 🔍 get_latest_data tool called: weather london
2024-01-15 10:30:46 - scraper - INFO - Successfully fetched weather data
2024-01-15 10:30:46 - agent - INFO - ✅ Agent response: In London: 12°C, Rainy...
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `ImportError: cannot import Tool` | Run `pip install -r requirements.txt` with updated versions |
| `GEMINI_API_KEY not found` | Set GEMINI_API_KEY in .env file |
| API timeout | Increase SCRAPE_TIMEOUT in .env |
| Rate limiting | Increase CACHE_EXPIRY to reduce API calls |
| Port 5000 in use | Change PORT in .env to 5001 |
| No response | Check internet connection and API key |

## API Documentation

Auto-generated interactive docs:
- **Swagger UI**: http://localhost:5000/docs
- **ReDoc**: http://localhost:5000/redoc

## Deployment

### Production with Gunicorn

```bash
pip install gunicorn
gunicorn app:app --workers 4 --worker-class uvicorn.workers.UvicornWorker
```

### Docker

```dockerfile
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV GEMINI_API_KEY=${GEMINI_API_KEY}
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "5000"]
```

## Future Enhancements

- [ ] WebSocket support for real-time updates
- [ ] User authentication
- [ ] Database persistence
- [ ] Advanced filtering
- [ ] CSV/JSON export
- [ ] Conversation history
- [ ] Multi-language support

## License

MIT

## Support

For issues:
1. Check `logs/agent.log` for error details
2. Verify GEMINI_API_KEY is set correctly
3. Ensure internet connection
4. Check that all dependencies are installed: `pip list`

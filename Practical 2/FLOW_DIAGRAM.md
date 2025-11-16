# AI Web Scraper Agent - Architecture & Flow

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        USER INTERFACE                            │
│                   (Web Dashboard / API)                          │
└────────────────────┬────────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────────┐
│                     FASTAPI APP (app.py)                          │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              Routes (routes/api.py)                    │   │
│  │  /api/query  /api/weather  /api/crypto  /api/news     │   │
│  └────────────────────┬────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────────┐
│            LANGGRAPH AGENT (agent/langgraph_agent.py)           │
│                                                                  │
│  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐        │
│  │   ROUTER     │──▶│ TOOL CALLER  │──▶│  ANALYZER    │        │
│  │ (Determine   │   │ (Execute     │   │  (Analyze    │        │
│  │  which tool) │   │  selected    │   │   results)   │        │
│  └──────────────┘   │  tool)       │   └──────────────┘        │
│                     └──────────────┘          │                 │
│                                               ▼                 │
│                                       ┌──────────────┐          │
│                                       │  RESPONDER   │          │
│                                       │ (Generate    │          │
│                                       │  response)   │          │
│                                       └──────────────┘          │
└─────────────────────────────────────────────────────────────────┘
                     │
         ┌───────────┼───────────┐
         │           │           │
         ▼           ▼           ▼
    ┌─────────┐ ┌────────┐ ┌────────┐
    │WEATHER  │ │ CRYPTO │ │ NEWS   │
    │SCRAPER  │ │SCRAPER │ │SCRAPER │
    └────┬────┘ └───┬────┘ └───┬────┘
         │          │          │
         └─────────────────────┘
                 │
         ┌───────┴────────┐
         │                │
         ▼                ▼
    ┌─────────────┐  ┌──────────┐
    │   CACHE     │  │  PARSER  │
    │  (Check &   │  │ (Clean   │
    │  Store)     │  │  data)   │
    └─────────────┘  └──────────┘
```

## Request Flow Diagram

```
User Query
    │
    ▼
┌─────────────────────────────┐
│ 1. ROUTER NODE              │
│ - Analyze user request      │
│ - Determine tool needed     │
│   (weather/crypto/news)     │
└────────┬────────────────────┘
         │
         ├─Weather Query────────────────────┐
         ├─Crypto Query─────────────────────┤
         ├─News Query───────────────────────┤
         └─No Tool Required─────────────────┤
                                            │
                    ┌───────────────────────┤
                    │                       │
                    ▼ (if tool needed)      │
         ┌──────────────────────────┐       │
         │ 2. TOOL CALLER NODES     │       │
         │ - Check cache first      │       │
         │ - Scrape if not cached   │       │
         │ - Handle retries/errors  │       │
         └────────┬─────────────────┘       │
                  │                         │
                  ▼                         │
         ┌──────────────────────────┐       │
         │ 3. PARSER/CLEANER        │       │
         │ - Format data            │       │
         │ - Clean unwanted info    │       │
         │ - Structure for LLM      │       │
         └────────┬─────────────────┘       │
                  │                         │
                  ▼                         │
         ┌──────────────────────────┐       │
         │ 4. ANALYZER NODE         │       │
         │ - Analyze data           │       │
         │ - Answer user question   │       │
         └────────┬─────────────────┘       │
                  │                         │
                  └───────────┬─────────────┘
                              │
                              ▼
                    ┌──────────────────────┐
                    │ 5. RESPONDER NODE    │
                    │ - Generate final     │
                    │   response to user   │
                    └──────────────────────┘
                              │
                              ▼
                         Return Response
```

## Data Flow - Scraping to Cache

```
User Request
    │
    ▼
Check Cache (Cache.get())
    │
    ├─ Cache Hit ──────────────────────┐
    │                                  │
    ├─ Cache Miss ─────────────────────┤
    │   │                              │
    │   ▼                              │
    │ Scraper.fetch()                  │
    │   ├─ Retry Logic (3 attempts)    │
    │   ├─ Error Handling              │
    │   └─ Return Raw Data             │
    │   │                              │
    │   ▼                              │
    │ Parser.clean_data()              │
    │   └─ Structured Output           │
    │   │                              │
    │   ▼                              │
    │ Cache.set()                      │
    │   └─ Store for 5 mins            │
    │                                  │
    └────────────┬─────────────────────┘
                 │
                 ▼
          Return to Agent
```

## Tool Details

### 1. Weather Tool
- **Source**: wttr.in API
- **Data**: Temperature, condition, humidity, wind
- **Cache**: 5 minutes
- **Fallback**: Cached data if API fails

### 2. Crypto Tool
- **Source**: CoinGecko API
- **Data**: Price, market cap, 24h change
- **Cache**: 5 minutes
- **Currencies**: Bitcoin, Ethereum, etc.

### 3. News Tool
- **Source**: HackerNews (web scrape)
- **Data**: Top stories, titles, URLs
- **Cache**: 5 minutes
- **Retry**: 3 attempts with backoff

## Error Handling

```
Request
    │
    ├─ Validation Error ──────────────────┐
    │                                     │
    ├─ Network Error (3 retries)          │
    │   ├─ Retry 1 (wait 2s) ────┐       │
    │   ├─ Retry 2 (wait 2s) ────┼─┐     │
    │   ├─ Retry 3 (wait 2s) ────┼─┼─┐   │
    │   └─ Return Error ──────────┼─┼─┤   │
    │                             │ │ │   │
    ├─ Parsing Error ────────────────────┤
    │                                     │
    └─ Return Error Response ────────────┘
```

## Key Features

1. **Smart Routing**: LLM determines which tool to use
2. **Caching**: 5-minute TTL cache to reduce API calls
3. **Retry Logic**: 3 attempts with 2-second backoff
4. **Error Handling**: Graceful degradation on failures
5. **Logging**: All operations logged for debugging
6. **Fast Response**: Uses cache when available
7. **Data Cleaning**: Formats data appropriately

## Performance Considerations

- Cache hits: < 50ms response
- Fresh data: ~2-5s (includes scraping + parsing)
- Max wait: ~15s (3 retries × 2s delay + processing)

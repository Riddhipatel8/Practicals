# Code Guide & Architecture

## Project Structure

The codebase is organized for modular, event-driven processing and production RAG:

- `app/`          : Application container; manages shared clients, loggers, and resource pooling
- `routing/`      : FastAPI route definitions (main API endpoints, including /summarize, /workflow, etc.)
- `functions/`    : Azure Function app (`function_app.py`), blob event handler for Event Grid automation
- `utils/core/`   : KnowledgeBase manager, coordinating build, query, and blob operations
- `utils/helper/` : Summarization, caching, logging, workflow orchestration, vector mechanics
- `ref/`, `config/`: Common code for file IO, constants, DB/exception handling
- `tests/`        : Automated tests

## Main Application Components

- **API (routing/routes.py):**
  - POST /summarize – Summarizes documents fetched by semantic query
  - POST /workflow – Multi-step orchestrated pipeline (retrieve, summarize, extract key points, answer)
  - POST /process-file-action-async, /build-knowledgebase – Ingest documents and build vector DB
  - POST /delete – Vector cleanup and soft-delete
  - POST /Query – RAG query and response
  - GET /health – Service liveness

- **Event-Driven Automation (functions/blob_trigger_function.py):**
  - Handles create, update, delete events from Azure Blob Storage (via Event Grid trigger)
  - Automatic vector/DB update or cleanup on file events, no manual steps needed
  - Uses KnowledgeBase helpers under utils/core/

- **KnowledgeBase (`utils/core/knowledgebase.py`):**
  - Automates vector, shard, and merged index creation for each file
  - Handles vector querying (top-K, context build, category filtering)
  - Provides all blob event handlers for build/update/delete

- **Summarization, Logging, Vector (utils/helper/):**
  - Summarizer/WorkflowOrchestrator for multi-step AI pipelines
  - StructuredLogger for JSON analytics logs
  - Vector for chunking, embedding, upload/download/merge of FAISS shards and artifacts

## Environment & Configuration

- Configure via `.env` file (or environment variables):
  - Azure, OpenAI, database (see README)
  - ENV=LOCAL enables local `.env` loading
  - Never commit secrets or `.env` to source control

Common keys:
- AZURE_EMBEDDING_ENDPOINT, AZURE_EMBEDDING_API_KEY, AZURE_EMBEDDING_MODEL, etc.
- AZURE_LLM_ENDPOINT, AZURE_LLM_API_KEY, AZURE_LLM_DEPLOYMENT_NAME
- AZURE_STORAGE_CONNECTION_STRING for blob
- DB_DRIVER, DB_SERVER, DB_NAME, DB_USER, DB_PASSWORD

## Coding & Style Practices

- Google-style docstrings at function/class/module level
- Centralized logging via App.logger and StructuredLogger (JSON logs)
- All metrics and operational actions are logged/traced with tokens, timing, and context
- Use strong typing (mypy, lint) where possible
- Validate all blob, index, and DB operations for success/failure; handle exceptions with detailed logs
- Use category-aware field for filtered search, merges, and API operations
- Modular cache-service for embedding/LLM clients (efficient pooling and resource management)
- Maintain a clean local state after operations (delete temp/shard dirs)

## Best Practices
- Run local server with `uvicorn routing.routes:fastAPI --reload ...`
- Deploy blob event `functions/` via Azure Functions for full automation
- Pass category and credentials for fine-grained, secure operations
- Keep your vector, DB, and blob schemas aligned
- Enable LangSmith via env for workflow/LLM trace analytics (optional)

## Endpoint Summary

| Method | Path                    | Description                                                |
|--------|-------------------------|------------------------------------------------------------|
| GET    | /health                 | Health status                                              |
| POST   | /process-file-action-async | Ingest and vectorize new document (async build)            |
| POST   | /delete                 | Soft deletes and triggers vector blob cleanup/re-merge      |
| POST   | /Query                  | Query KB (semantic retrieval + LLM answer)                  |
| POST   | /summarize              | Summarizes top-k retrieved context chunks                   |
| POST   | /workflow               | Orchestrated multi-step document workflow                   |

## Troubleshooting

- Import errors: Check your active virtualenv and make sure to install all dependencies
- Embeddings/LLM errors: Verify relevant Azure endpoint and key values, and quota
- Azure blob errors: Check connection string and container permissions
- DB errors: Ensure ODBC and user/stored procs are available and up to date
- Function deployment: Use Azure deployment logs for diagnosing automation issues

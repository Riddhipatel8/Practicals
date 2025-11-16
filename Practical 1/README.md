# RAG System with Blob Event Handling and Workflow Automation

A production-ready FastAPI-based Retrieval-Augmented Generation (RAG) system that processes documents from Azure Blob Storage, generates vector embeddings, and answers queries using Azure OpenAI LLM. Includes Azure Functions for automation, comprehensive observability, and multi-step workflow orchestration.

## Features

✅ **Document Ingestion Pipeline**
- Support for PDF, DOCX, CSV, XLSX files
- Automatic text extraction and image processing
- Semantic chunking with configurable overlap

✅ **Vector Storage & Retrieval**
- FAISS-based vector indexing
- Shard management with automatic merging
- Category-based filtering for queries and operations

✅ **Blob Event Automation**
- Azure Function (see `functions/`) triggered by Event Grid blob events (create, update, delete)
- Automatic vector creation, re-indexing, and cleanup upon blob activity—no manual intervention required
- Category-aware triggers and resource pooling

✅ **Workflow Automation & Summarization**
- Multi-step workflow orchestration (state machine pattern) via `/workflow` endpoint
- Advanced summarization with key point extraction using `/summarize`
- LangGraph-compatible state transitions
- Category-level filtering supported

✅ **Observability**
- Structured JSON logging for analytics
- LangSmith tracing integration
- Token usage tracking, performance metrics, and request timing

## Project Structure

```
final_code/
  app/              # Main application container (init, shared clients)
  routing/          # FastAPI router(s) and main HTTP endpoints
  utils/core/       # Knowledge base, vectorization, and helper tools
  utils/helper/     # Caching, LLM, summarization, logging, workflow orchestrator, etc.
  functions/        # Azure Function for blob event triggers and automation
  ref/, config/     # Common file operations, constants, and reusable pieces
  tests/
```

## Quick Start

### Prerequisites

- Python 3.8+
- Azure Blob Storage account
- Azure OpenAI deployment
- SQL Server database (for logging)

### Installation

```bash
# Clone and setup
git clone <repo>
cd <name of folder>

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Configuration

Create a `.env` file (or set environment variables):

```dotenv
# Azure Storage
AZURE_STORAGE_CONNECTION_STRING=<your-connection-string>

# Azure OpenAI (Embeddings/LLM)
AZURE_EMBEDDING_ENDPOINT=...
AZURE_EMBEDDING_API_KEY=...
AZURE_EMBEDDING_API_VERSION=2023-05-15
AZURE_EMBEDDING_MODEL=text-embedding-ada-002
AZURE_LLM_ENDPOINT=...
AZURE_LLM_API_KEY=...
AZURE_LLM_API_VERSION=2023-05-15
AZURE_LLM_DEPLOYMENT_NAME=gpt-35-turbo

# Database
DB_DRIVER=ODBC Driver 17 for SQL Server
DB_SERVER=<your-server>
DB_NAME=<your-database>
DB_USER=<username>
DB_PASSWORD=<password>

# Application Specific
CLIENT_ID=your-client-id
SUBSCRIPTION_ID=your-subscription-id
BUILD_TYPE=development
ENV=LOCAL

# LangSmith (optional)
LANGSMITH_ENABLED=true
LANGSMITH_API_KEY=<your-langsmith-key>
LANGSMITH_PROJECT=rag-pipeline
```

### Running Locally

```bash
# Start HTTP API server (main endpoints)
uvicorn routing.routes:fastAPI --reload --host 0.0.0.0 --port 8000

# Run the end-to-end notebook demo
python notebooks/01_end_to_end_demo.py
```

For event-driven automation:
- Deploy `functions/` via Azure Functions for blob event grid automation. Blob triggers will invoke vector creation/update/delete automatically.

## Endpoints

| Method | Path                              | Description                         |
|--------|-----------------------------------|-------------------------------------|
| GET    | /health                          | Health check                        |
| POST   | /process-file-action-async        | Ingests/builds new knowledge base   |
| POST   | /build-knowledgebase              | Alternate name for above            |
| POST   | /delete                           | Delete and cleanup KB entry         |
| POST   | /Query                            | Query with retrieval, context build |
| POST   | /summarize                        | Summarize top-K retrieved chunks    |
| POST   | /workflow                         | Multi-step workflow: retrieve, summarize, extract, answer |

### Request/Response Reference
- See `code_guide.md` for request schema and required headers/parameters for each endpoint.
- Category can be supplied for any operation for filtering/fine-grained queries.

## Troubleshooting

- Ensure your virtual environment is active and all dependencies installed.
- Verify Azure endpoints, deployment names, and API keys if LLM/embedding calls fail.
- Confirm DB connectivity and stored procedures are working for logging.
- For blob automation, check Azure Function deployment logs for errors.
# Complete Request and Vector Processing Flow

## High-Level Architecture

This document outlines the high-level flow of requests, automation triggers, and the end-to-end vector processing pipeline implemented by the service.

```mermaid
graph TD
    %% Request Entry Points
    A[API/Blob Event] --> B{Trigger Type}
    B -->|API Request| C{Endpoint Type}
    B -->|Blob Storage Event| D[Azure Function: Blob Handler]
    D -->|create/Update/Delete| C
    
    %% API Paths
    C -->|create knowledgebase(vectors)|
    C -->|Delete| E
    C -->|Query| E
    
    %% Validation
    F -->|Build|
    G --> H[Extract Content]
    H --> I[Upload Images to blob storage container, replase image position in content with its url]
    I --> J[Generate Vectors]
    J --> K[Upload Shards]
    K --> L[Merge Index]
    L --> M[Log Metrics]

    F -->|Update| N[Delete Old Blobs]
    N --> G

    F -->|Delete| O[Soft Delete DB Record]
    O --> P[Delete Blobs]
    P --> Q[Re-merge Index]
    Q --> M

    %% Query Path
    F -->|Query| R[Generate Query Embedding]
    R --> S[Load Merged Index]
    S --> T[FAISS Search]
    T --> U[Build Context]
    U --> V[Call Azure LLM]
    V --> M

    %% Workflow and Summarization Path
    F -->|Workflow/Summarize| W[Retrieve Top-K]
    W --> X[Summarize Chunks]
    X --> Y[Extract Key Points]
    Y --> V

    %% Error Handling
    E -->|Invalid| Z[Return 403]
    M -->|Success| AA[Return 200]
    M -->|Error| AB[Return 500]

    %% Caching
    S -.->|Cache Hit| T
    S -.->|Cache Miss| AC[Download from Blob]
    AC --> T
```

## Detailed Flow

### Automation and Triggers

- Incoming requests may be triggered via API (HTTP) or Azure Blob Storage events (via Event Grid/Azure Functions).
- Blob events (create, update, delete) trigger Azure Functions which invoke vector processing and cleanup automatically via KnowledgeBase helpers.

### Request Flow

- Requests are routed to appropriate handlers based on endpoint or blob event.
- Category-aware filtering is supported throughout the processing and query routines.
- Client validation always occurs before resource access.

### Main Processing (Build/Update/Delete/Query)

- Files are saved, extracted, and processed into vectors/shards.
- Shard management, merging, and index updates occur as needed.
- Queries (including via workflow endpoints) retrieve chunked data, optionally run through summarization and key-point extraction, and return LLM-powered responses.

### Workflow Orchestration

- Multi-step pipelines (retrieve, summarize, extract key points, answer) are available via `/workflow` endpoints.
- Modular cache and resource pooling is used for LLM and embedding clients.

### Observability and Error Handling

- Structured logging (JSON) is performed at each major step for operational analytics.
- LangSmith tracing can be enabled for workflow and LLM monitoring.

### Caching Layer

- Index and embedding client caching, plus category-based data paths.
- Azure client pooling for embeddings and chat models.

### Error Handling

- Consistent error response format.
- Standardized HTTP status codes.
- Centralized exception logging and reporting via logger and structured logs.

Vector creation flow

[Document Sources]
SharePoint / OneDrive / Blob Storage / Local Folder
       ↓ (new file trigger)
[Azure Data Factory Pipeline] → copies file to "raw-docs" Blob container

→ triggers Azure Function -> vector generate -> stored index files in the blob storage

 ┌─────────────────────────────────────────────────────────
 │       Azure Blob Storage (Event Grid)     
 │  ┌──────────┐  ┌──────────┐  ┌──────────┐               
 │  │ Created  │  │ Updated  │  │ Deleted  │               
 │  └──────────┘  └──────────┘  └──────────┘               
 └─────────────────────────────────────────────────────────
                           │
                           ▼
 ┌─────────────────────────────────────────────────────────
 │          Azure Function (blob_trigger_function)
 │  • Extract blob_id = "{container}/{blob_name}"          
 │  • Parse Event Grid event data                          
 │  • Route to KnowledgeBase handler                       
 └─────────────────────────────────────────────────────────
                           │
             ┌─────────────┼─────────────┐
             ▼             ▼             ▼
 ┌──────────────────┐ ┌──────────────┐ ┌──────────────┐
 │  __create()      │ │ __update()   │ │ __delete()   │
 │                  │ │              │ │              │
 │ 1. Download blob │ │ 1. Download  │ │ 1. Soft del  │
 │ 2. Extract text  │ │ 2. Delete old│ │ 2. Del blobs │
 │ 3. Generate vec  │ │ 3. Regen vec │ │ 3. Re-merge  │
 │ 4. Upload shards │ │ 4. Reindex   │ │ 4. Reindex   │
 │ 5. Merge index   │ │              │ │              │
 └──────────────────┘ └──────────────┘ └──────────────┘
                           │
             ┌─────────────┴─────────────┐
             ▼                           ▼
 ┌──────────────────────────┐ ┌──────────────────────────┐
 │   Vector Operations      │ │   Observability          │
 │ • FAISS indexing         │ │ • Structured logging     │
 │ • Shard management       │ │ • LangSmith tracing      │
 │ • Index merging          │ │ • Metrics collection     │
 └──────────────────────────┘ └──────────────────────────┘
             │
             ▼
 ┌──────────────────────────┐
 │   Query Flow             │
 │ • Generate embedding     │
 │ • FAISS search           │
 │ • Build context          │
 │ • Call Azure OpenAI LLM  │
 │ • Return answer          │
 └──────────────────────────┘


 query flow:

USER QUERY
     │
     ▼
┌─────────────────────────────────────────┐
│   1. RETRIEVE (KnowledgeBase)           │
│   - Generate embedding                  │
│   - FAISS search for top-k chunks       │
│   - Filter by category (optional)       │
└─────────────────────────────────────────┘
     │
     ▼ (chunks)
┌─────────────────────────────────────────┐
│   2. SUMMARIZE (Summarizer)             │
│   - Combine chunks                      │
│   - Call Azure OpenAI LLM               │
│   - Return cohesive summary             │
└─────────────────────────────────────────┘
     │
     ▼ (summary)
┌─────────────────────────────────────────┐
│   3. EXTRACT KEY POINTS (Optional)      │
│   - Parse summary                       │
│   - Extract numbered list               │
│   - Return key insights                 │
└─────────────────────────────────────────┘
     │
     ▼
┌─────────────────────────────────────────┐
│   RESULT                                │
│   - Summary + Key Points                │
│   - Token usage                         │
│   - Execution time                      │
└─────────────────────────────────────────┘
    
MULTI-STEP WORKFLOWS (State Machine-based):
    
┌──────────────────────────────────────────────────────────┐
│ WorkflowOrchestrator (State Machine)                     │
│                                                          │
│ ├─ RETRIEVE_ONLY                                        │
│ │  └─ Retrieve → Answer                                │
│ │                                                       │
│ ├─ RETRIEVE_AND_SUMMARIZE                              │
│ │  └─ Retrieve → Summarize → Answer                   │
│ │                                                       │
│ └─ RETRIEVE_SUMMARIZE_EXTRACT                          │
│    └─ Retrieve → Summarize → Extract Points → Answer  │
│                                                          │
└──────────────────────────────────────────────────────────┘
"""
# Complete Request and Vector Processing Flow

## High-Level Architecture

This document outlines the high-level flow of requests, automation triggers, and the end-to-end vector processing pipeline implemented by the service.

```mermaid
flowchart TD
    Start[API or Blob Event] --> TriggerType{Trigger Type}
    TriggerType -- API Request --> Endpoint{Endpoint Type}
    TriggerType -- Blob Storage Event --> BlobHandler[Azure Function Blob Handler]
    BlobHandler --> Endpoint
    Endpoint -- Create --> KBProcess[Knowledgebase Vector Pipeline]
    Endpoint -- Delete --> HandleDelete[Delete Handler]
    Endpoint -- Query --> HandleQuery[Query Handler]
    KBProcess --> MainProcess[Build Update Query Handler]
    MainProcess --> ContentTask[Upload and Extract Content]
    ContentTask --> VecGen[Generate Vectors]
    VecGen --> ShardUpload[Upload Shards]
    ShardUpload --> IndexMerge[Merge Index]
    IndexMerge --> Metrics[Log Metrics]
    HandleDelete --> Return403[Return 403]
    Metrics --> Return200[Return 200]
    Metrics --> Return500[Return 500]
    MainProcess -- Query --> QFlow[Query Flow]
    QFlow --> QEmbed[Generate Embedding]
    QEmbed --> MergedIdx[Load Merged Index]
    MergedIdx --> FaissSearch[FAISS Search]
    FaissSearch --> BuildCtx[Build Context]
    BuildCtx --> LLMCall[Call Azure LLM]
    LLMCall --> Metrics
```

## Step-by-Step Processing

- **Automation/Triggers**
  - Triggered via API (HTTP) or Azure Blob Storage events.
  - Blob events: create, update, delete trigger Azure Functions and kick off processing.

- **Request Routing**
  - Routing by endpoint type: creation, update, delete, or query.
  - Category-aware filtering and client validation.

- **Processing Actions**
  - File saved, images uploaded and content extracted, text/vectors generated.
  - Shard management, index merging, logging metrics.
  - Consistent validation and error response steps.

- **Querying and Summarization**
  - Query path: generate embedding, FAISS search for relevant vectors, build LLM prompt context, call LLM, return result.

- **Workflow Orchestration**
  - Multi-step pipelines: retrieve, summarize, extract key points, answer. Uses state machine patterns.

- **Observability and Error Handling**
  - Structured JSON logging, traced with LangSmith (optional), and centralized error handling.

- **Caching**
  - Index/embedding cache, Azure resource pooling.

---

## Vector Creation Flow

```mermaid
flowchart TD
    Source[Document Source] --> ADF[Copy To Blob]
    ADF --> Blob[Blob Storage]
    Blob --> AzFunc[Azure Function]
    AzFunc -- Created --> Create[Create]
    AzFunc -- Updated --> Update[Update]
    AzFunc -- Deleted --> Delete[Delete]
    Create --> CDownload[Download]
    CDownload --> CExtract[Extract]
    CExtract --> CGen[Generate Vectors]
    CGen --> CShards[Upload Shards]
    CShards --> CMerge[Merge Index]
    Update --> UDownload[Download]
    UDownload --> UDelete[Delete Old Blobs]
    UDelete --> URegen[Regenerate Vectors]
    URegen --> UReindex[Reindex]
    Delete --> DSoft[Soft Delete Record]
    DSoft --> DBlobs[Delete Blobs]
    DBlobs --> DRemerge[Re-merge Index]
    CMerge --> Ops[Shard Management and Logging]
    UReindex --> Ops
    DRemerge --> Ops
    Ops --> QF[Query Flow]
    QF --> QE1[Generate Embedding]
    QE1 --> QE2[FAISS Search]
    QE2 --> QE3[Build Context]
    QE3 --> QE4[Call LLM]
    QE4 --> QE5[Return Answer]
```

---

## Query Flow

```mermaid
flowchart TD
    UserQuery[User Query] --> Retrieve[Retrieve]
    Retrieve --> Summarize[Summarize]
    Summarize --> Extract[Extract Points]
    Extract --> Result[Result]
```
- **1. RETRIEVE:**
  - Generate embedding
  - FAISS search for top-k chunks
  - (Optional) filter by category
- **2. SUMMARIZE (optional):**
  - Merge chunks
  - Summarize with LLM
- **3. KEY POINTS (optional):**
  - Parse summary
  - Extract key insights
- **4. RESULT:**
  - Return summary/key points, usage, timing

---

## Multi-step Workflows

```mermaid
flowchart TD
    Orchestrator[Workflow Orchestrator]
    Orchestrator --> RetrieveOnly[Retrieve Only]
    Orchestrator --> RetrieveSummarize[Retrieve And Summarize]
    Orchestrator --> RetrieveSummarizeExtract[Retrieve Summarize Extract]
```
- **Retrieve Only:** Retrieve → Answer
- **Retrieve And Summarize:** Retrieve → Summarize → Answer
- **Retrieve Summarize Extract:** Retrieve → Summarize → Extract Key Points → Answer

---

## Observability and Error Handling

- **Logging**: Structured logs (JSON), LangSmith tracing
- **Error Handling**: Consistent HTTP status, centralized reporting
- **Caching**: Index/embedding, category-based, Azure pooling

---

*This documentation now uses strictly GitHub-compatible Mermaid diagrams and clean step breakdowns. For new diagrams, use simple IDs and alphanumeric node labels only.*
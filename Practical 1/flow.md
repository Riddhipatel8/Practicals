# Complete Request and Vector Processing Flow

## High-Level Architecture

This document outlines the high-level flow of requests, automation triggers, and the end-to-end vector processing pipeline implemented by the service.

```mermaid
flowchart TD
    A[API/Blob Event] --> B{Trigger Type}
    B -->|API Request| C{Endpoint Type}
    B -->|Blob Storage Event| D[Azure Function: Blob Handler]
    D -->|create/Update/Delete| C
    C -->|create knowledgebase(vectors)| KB[Knowledgebase Vector Pipeline]
    C -->|Delete| E[Handle Delete]
    C -->|Query| QHandler[Handle Query]
    KB --> F[Build/Update/Query Handler]
    F --> G[Upload Images, Extract Content]
    G --> H[Generate Vectors]
    H --> I[Upload Shards]
    I --> J[Merge Index]
    J --> K[Log Metrics]
    E -->|Invalid| X[Return 403]
    K -->|Success| Y[Return 200]
    K -->|Error| Z[Return 500]
    F -->|Query| QA[Query Flow]
    QA --> QB[Generate Query Embedding]
    QB --> QC[Load Merged Index]
    QC --> QD[FAISS Search]
    QD --> QE[Build Context]
    QE --> QF[Call Azure LLM]
    QF --> K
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
    src[Document Source\\n(SharePoint, OneDrive, Blob, Local)] -- New File Trigger --> adf[Azure Data Factory Pipeline]
    adf --> blob["raw-docs" Blob Container]
    blob -- Event Grid --> af[Azure Function: blob_trigger_function]
    af -- Created --> create[__create()]
    af -- Updated --> update[__update()]
    af -- Deleted --> delete[__delete()]
    create --> c1[1. Download blob]
    c1 --> c2[2. Extract text]
    c2 --> c3[3. Generate vectors]
    c3 --> c4[4. Upload shards]
    c4 --> c5[5. Merge index]
    update --> u1[1. Download (new)]
    u1 --> u2[2. Delete old blobs]
    u2 --> u3[3. Regenerate vectors]
    u3 --> u4[4. Reindex]
    delete --> d1[1. Soft delete record]
    d1 --> d2[2. Delete blobs]
    d2 --> d3[3. Re-merge index]

    subgraph Vector Ops
      V1[FAISS indexing]
      V2[Shard management]
      V3[Index merging]
      V4[Structured logging]
      V5[LangSmith tracing]
      V6[Metrics collection]
    end
    c5 & u4 & d3 --> V1
    V1 --> V2 --> V3 --> V4 --> V5 --> V6
    V6 --> queryf[Query Flow]
    queryf --> q1[Generate embedding]
    q1 --> q2[FAISS search]
    q2 --> q3[Build context]
    q3 --> q4[Call Azure OpenAI LLM]
    q4 --> q5[Return answer]
```

---

## Query Flow

```mermaid
flowchart TD
    UQ[User Query] --> R1[RETRIEVE (KnowledgeBase): Embedding, FAISS search, Filter]
    R1 --> S1[SUMMARIZE: Combine Chunks, LLM Summary]
    S1 --> E1[EXTRACT KEY POINTS: Parse, List, Insights]
    E1 --> RES[RESULT: Summary, Key Points, Usage]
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
    O[WorkflowOrchestrator (State Machine)]
    O --> RO[RETRIEVE_ONLY: Retrieve \u2192 Answer]
    O --> RS[RETRIEVE_AND_SUMMARIZE: Retrieve \u2192 Summarize \u2192 Answer]
    O --> RSE[RETRIEVE_SUMMARIZE_EXTRACT: Retrieve \u2192 Summarize \u2192 Extract \u2192 Answer]
```
- **RETRIEVE_ONLY:** Retrieve -> Answer
- **RETRIEVE_AND_SUMMARIZE:** Retrieve -> Summarize -> Answer
- **RETRIEVE_SUMMARIZE_EXTRACT:** Retrieve -> Summarize -> Extract Key Points -> Answer

---

## Observability and Error Handling

- **Logging**: Structured logs (JSON), LangSmith tracing
- **Error Handling**: Consistent HTTP status, centralized reporting
- **Caching**: Index/embedding, category-based, Azure pooling

---

*This documentation replaces legacy ASCII diagrams with GitHub-friendly Mermaid diagrams and clear step breakdowns. For any new diagrams, copy the "```mermaid" block and adjust nodes as needed.*
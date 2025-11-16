"""
End-to-end demonstration of RAG system with blob triggers and observability.

This script demonstrates:
1. File upload → __create flow
2. File update → __update flow
3. File delete → __delete flow
4. Query → __ask flow
5. Structured logging and tracing
"""

import json
import sys
import os
from datetime import datetime

# Add parent to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.core.knowledgebase import KnowledgeBase
from azure.storage.blob import BlobServiceClient


def demo_create_flow():
    """
    Demonstrate the file create flow:
    
    Event Grid trigger → extract blob_id → __create → 
    download blob → generate vectors → upload shards → merge index
    """
    print("\n" + "="*80)
    print("DEMO 1: File Create Flow (BlobCreated Event)")
    print("="*80)
    
    # Simulate Event Grid event
    event = {
        "eventType": "Microsoft.Storage.BlobCreated",
        "data": {
            "url": "http://127.0.0.1:10000/devstoreaccount1/documents/sample.pdf",
            "fileName": "sample.pdf",
            "container": "documents"
        }
    }
    
    print(f"\n📨 Event Grid Event Received:")
    print(json.dumps(event, indent=2))
    
    # Initialize KnowledgeBase
    kb = KnowledgeBase(
        blob_connection_string="UseDevelopmentStorage=true",
        client_id="demo-client",
        subscription_id="demo-subscription"
    )
    
    try:
        print(f"\n🔄 Processing BlobCreated event...")
        kb.handle_blob_event(event)
        print("✅ File create completed successfully!")
    except Exception as e:
        print(f"❌ Error: {str(e)}")


def demo_update_flow():
    """
    Demonstrate the file update flow:
    
    Event Grid trigger → extract blob_id → __update →
    delete old blobs → download new blob → regenerate vectors
    """
    print("\n" + "="*80)
    print("DEMO 2: File Update Flow (BlobUpdated Event)")
    print("="*80)
    
    # Simulate Event Grid event
    event = {
        "eventType": "Microsoft.Storage.BlobUpdated",
        "data": {
            "url": "http://127.0.0.1:10000/devstoreaccount1/documents/sample.pdf",
            "fileName": "sample.pdf",
            "container": "documents"
        }
    }
    
    print(f"\n📨 Event Grid Event Received:")
    print(json.dumps(event, indent=2))
    
    # Initialize KnowledgeBase
    kb = KnowledgeBase(
        blob_connection_string="UseDevelopmentStorage=true",
        client_id="demo-client",
        subscription_id="demo-subscription"
    )
    
    try:
        print(f"\n🔄 Processing BlobUpdated event...")
        kb.handle_blob_event(event)
        print("✅ File update completed successfully!")
    except Exception as e:
        print(f"❌ Error: {str(e)}")


def demo_delete_flow():
    """
    Demonstrate the file delete flow:
    
    Event Grid trigger → extract blob_id → __delete →
    soft delete in DB → delete vector blobs → re-merge index
    """
    print("\n" + "="*80)
    print("DEMO 3: File Delete Flow (BlobDeleted Event)")
    print("="*80)
    
    # Simulate Event Grid event
    event = {
        "eventType": "Microsoft.Storage.BlobDeleted",
        "data": {
            "url": "http://127.0.0.1:10000/devstoreaccount1/documents/sample.pdf",
            "fileName": "sample.pdf",
            "container": "documents"
        }
    }
    
    print(f"\n📨 Event Grid Event Received:")
    print(json.dumps(event, indent=2))
    
    # Initialize KnowledgeBase
    kb = KnowledgeBase(
        blob_connection_string="UseDevelopmentStorage=true",
        client_id="demo-client",
        subscription_id="demo-subscription"
    )
    
    try:
        print(f"\n🔄 Processing BlobDeleted event...")
        kb.handle_blob_event(event)
        print("✅ File delete completed successfully!")
    except Exception as e:
        print(f"❌ Error: {str(e)}")


def demo_query_flow():
    """
    Demonstrate the query flow:
    
    User question → generate embedding → FAISS search →
    build context → call LLM → return answer with token usage
    """
    print("\n" + "="*80)
    print("DEMO 4: Query Flow (Ask Operation)")
    print("="*80)
    
    # Initialize KnowledgeBase
    kb = KnowledgeBase(
        blob_connection_string="UseDevelopmentStorage=true",
        client_id="demo-client",
        subscription_id="demo-subscription"
    )
    
    # Example query
    question = "What is the company policy on remote work?"
    
    print(f"\n❓ User Question: {question}")
    print(f"📁 Category Filter: HR")
    
    try:
        print(f"\n🔄 Processing query...")
        result = kb.ask(
            question=question,
            chat_history=None,
            container="knowledge-base",
            category="HR"
        )
        
        if result["success"]:
            print(f"\n✅ Answer Generated:")
            print(f"   {result['answer']}")
            print(f"\n📊 Token Usage:")
            print(f"   - Input tokens: {result['input_tokens']}")
            print(f"   - Output tokens: {result['output_tokens']}")
            print(f"   - Embedding tokens: {result['embedding_tokens']}")
            print(f"   - Total: {result['input_tokens'] + result['output_tokens'] + result['embedding_tokens']}")
        else:
            print(f"\n❌ Query failed: {result.get('error_message')}")
    except Exception as e:
        print(f"❌ Error: {str(e)}")


def print_architecture():
    """Print system architecture overview."""
    print("\n" + "="*80)
    print("RAG SYSTEM ARCHITECTURE")
    print("="*80)
    
    architecture = """
    ┌─────────────────────────────────────────────────────────────────┐
    │                     Azure Blob Storage (Event Grid)              │
    │  ┌──────────┐  ┌──────────┐  ┌──────────┐                      │
    │  │ Created  │  │ Updated  │  │ Deleted  │                      │
    │  └──────────┘  └──────────┘  └──────────┘                      │
    └─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                  Azure Function (blob_trigger_function.py)       │
    │  • Extract blob_id = "{container}/{blob_name}"                  │
    │  • Parse Event Grid event data                                   │
    │  • Route to KnowledgeBase handler                                │
    └─────────────────────────────────────────────────────────────────┘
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
    """
    print(architecture)


if __name__ == "__main__":
    print("\n🚀 RAG System End-to-End Demo")
    print("=" * 80)
    
    # Print architecture
    print_architecture()
    
    # Run demos (comment out based on your setup)
    try:
        print("\n⚠️  Note: These demos require:")
        print("   - Azurite running locally (or Azure Storage)")
        print("   - Azure OpenAI endpoints configured")
        print("   - Database connections available")
        
        # Uncomment to run demos:
        # demo_create_flow()
        # demo_update_flow()
        # demo_delete_flow()
        # demo_query_flow()
        
    except Exception as e:
        print(f"\n❌ Demo error: {str(e)}")

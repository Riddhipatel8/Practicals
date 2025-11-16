"""
Demonstration of summarization and workflow orchestration features.

Shows:
1. Simple text summarization
2. Chunk summarization
3. Key point extraction
4. Multi-step workflows
"""

import json
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.core.knowledgebase import KnowledgeBase
from utils.helper.summarizer import Summarizer
from utils.helper.workflow_orchestrator import WorkflowOrchestrator, WorkflowType
from utils.helper.cache import CacheService


def demo_text_summarization():
    """Demo: Simple text summarization."""
    print("\n" + "="*80)
    print("DEMO 1: Text Summarization")
    print("="*80)
    
    sample_text = """
    Remote work has transformed the modern workplace. Employees can now work from 
    anywhere, reducing commute times and improving work-life balance. Companies benefit 
    from access to global talent pools and increased productivity. However, remote work 
    also presents challenges including communication barriers, team cohesion issues, and 
    cybersecurity concerns. Organizations must develop clear remote work policies, 
    invest in collaboration tools, and ensure proper security measures are in place.
    """
    
    try:
        cache_service = CacheService()
        summarizer = Summarizer(cache_service)
        
        print(f"\n📄 Original Text ({len(sample_text)} chars):")
        print(sample_text)
        
        print("\n🔄 Generating summaries in different styles...")
        
        # Short bullet points
        result1 = summarizer.summarize_text(
            sample_text,
            summary_length="short",
            style="bullet_points"
        )
        print(f"\n✅ Short Bullet Points:")
        print(result1["summary"])
        print(f"   Tokens: Input={result1['input_tokens']}, Output={result1['output_tokens']}")
        
        # Medium paragraph
        result2 = summarizer.summarize_text(
            sample_text,
            summary_length="medium",
            style="paragraph"
        )
        print(f"\n✅ Medium Paragraph:")
        print(result2["summary"])
        
        # Key points extraction
        key_points_result = summarizer.extract_key_points(sample_text, max_points=5)
        print(f"\n✅ Key Points:")
        for i, point in enumerate(key_points_result["key_points"], 1):
            print(f"   {i}. {point}")
        
    except Exception as e:
        print(f"❌ Error: {str(e)}")


def demo_chunk_summarization():
    """Demo: Summarize multiple retrieved chunks."""
    print("\n" + "="*80)
    print("DEMO 2: Chunk Summarization (Multi-document)")
    print("="*80)
    
    chunks = [
        "The company's remote work policy allows employees to work from home up to 3 days per week.",
        "Employees must maintain regular communication with their team through scheduled meetings.",
        "All remote workers must use company-provided VPN and follow cybersecurity guidelines.",
        "Managers are responsible for tracking productivity and ensuring team cohesion.",
        "The company provides equipment allowance and internet stipend for remote workers."
    ]
    
    try:
        cache_service = CacheService()
        summarizer = Summarizer(cache_service)
        
        print(f"\n📚 {len(chunks)} Policy Chunks:")
        for i, chunk in enumerate(chunks, 1):
            print(f"   {i}. {chunk}")
        
        print("\n🔄 Generating cohesive summary...")
        result = summarizer.summarize_chunks(chunks, summary_length="medium")
        
        print(f"\n✅ Combined Summary:")
        print(result["summary"])
        print(f"   Tokens: Input={result['input_tokens']}, Output={result['output_tokens']}")
        
    except Exception as e:
        print(f"❌ Error: {str(e)}")


def demo_workflow_orchestration():
    """Demo: Multi-step workflow execution."""
    print("\n" + "="*80)
    print("DEMO 3: Workflow Orchestration")
    print("="*80)
    
    try:
        kb = KnowledgeBase(
            blob_connection_string="UseDevelopmentStorage=true",
            client_id="demo-client",
            subscription_id="demo-subscription"
        )
        
        cache_service = CacheService()
        summarizer = Summarizer(cache_service)
        orchestrator = WorkflowOrchestrator(kb, summarizer)
        
        query = "What is the company's remote work policy?"
        
        print(f"\n❓ Query: {query}")
        print(f"📊 Workflow Type: RETRIEVE_AND_SUMMARIZE")
        
        print("\n🔄 Executing workflow...")
        result = orchestrator.execute_workflow(
            workflow_type=WorkflowType.RETRIEVE_AND_SUMMARIZE,
            query=query,
            container="knowledge-base",
            category="HR",
            summary_length="medium"
        )
        
        print(f"\n✅ Workflow Result:")
        print(json.dumps(result, indent=2))
        
    except Exception as e:
        print(f"❌ Error: {str(e)}")


def print_architecture():
    """Print summarization architecture."""
    print("\n" + "="*80)
    print("SUMMARIZATION WORKFLOW ARCHITECTURE")
    print("="*80)
    
    architecture = """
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
    print(architecture)


if __name__ == "__main__":
    print("\n🚀 Summarization & Workflow Automation Demo")
    print("=" * 80)
    
    # Print architecture
    print_architecture()
    
    # Run demos
    try:
        print("\n⚠️  Note: These demos require:")
        print("   - Azure OpenAI endpoints configured")
        print("   - FAISS indices created")
        print("   - Database connections available")
        
        # Uncomment to run demos:
        # demo_text_summarization()
        # demo_chunk_summarization()
        # demo_workflow_orchestration()
        
        print("\n✅ To run demos, uncomment the demo_* calls in __main__")
        
    except Exception as e:
        print(f"\n❌ Demo error: {str(e)}")

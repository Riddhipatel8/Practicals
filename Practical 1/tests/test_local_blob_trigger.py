import os
import sys
import json
import base64
from datetime import datetime
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from dotenv import load_dotenv
from utils.core.knowledgebase import KnowledgeBase

load_dotenv()

def create_test_event(event_type: str, file_name: str, container: str = "test-container") -> dict:
    """
    Create a mock Event Grid event for testing.
    
    Args:
        event_type (str): Type of event (e.g., 'Microsoft.Storage.BlobCreated')
        file_name (str): Name of the blob
        container (str): Container name
        
    Returns:
        dict: Mock event data
    """
    return {
        "eventType": event_type,
        "data": {
            "url": f"https://yourstorageaccount.blob.core.windows.net/{container}/{file_name}",
            "fileName": file_name,
            "container": container,
        }
    }

def read_test_file_as_base64(file_path: str) -> str:
    """
    Read a test file and convert to base64.
    
    Args:
        file_path (str): Path to the test file
        
    Returns:
        str: Base64-encoded file content
    """
    with open(file_path, 'rb') as f:
        return base64.b64encode(f.read()).decode('utf-8')

def test_blob_created():
    """Test the handle_blob_event method for BlobCreated event"""
    print("\n" + "="*80)
    print("TEST: BlobCreated Event")
    print("="*80)
    
    try:
        # Initialize KnowledgeBase
        blob_conn_str = os.getenv('AZURE_STORAGE_CONNECTION_STRING')
        client_id = os.getenv('CLIENT_ID', 'test-client')
        subscription_id = os.getenv('SUBSCRIPTION_ID', 'test-subscription')
        
        kb = KnowledgeBase(
            blob_connection_string=blob_conn_str,
            client_id=client_id,
            subscription_id=subscription_id
        )
        
        # Create a mock event
        event = create_test_event('Microsoft.Storage.BlobCreated', 'test_document.pdf')
        
        print(f"Mock Event: {json.dumps(event, indent=2)}")
        print("\nCalling handle_blob_event...")
        
        # Note: This will fail because handle_blob_event needs actual blob data
        # See implementation notes below
        kb.handle_blob_event(event)
        
        print("✓ BlobCreated event handled successfully")
        
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        import traceback
        traceback.print_exc()

def test_blob_deleted():
    """Test the handle_blob_event method for BlobDeleted event"""
    print("\n" + "="*80)
    print("TEST: BlobDeleted Event")
    print("="*80)
    
    try:
        blob_conn_str = os.getenv('AZURE_STORAGE_CONNECTION_STRING')
        client_id = os.getenv('CLIENT_ID', 'test-client')
        subscription_id = os.getenv('SUBSCRIPTION_ID', 'test-subscription')
        
        kb = KnowledgeBase(
            blob_connection_string=blob_conn_str,
            client_id=client_id,
            subscription_id=subscription_id
        )
        
        event = create_test_event('Microsoft.Storage.BlobDeleted', 'test_document.pdf')
        
        print(f"Mock Event: {json.dumps(event, indent=2)}")
        print("\nCalling handle_blob_event...")
        
        kb.handle_blob_event(event)
        
        print("✓ BlobDeleted event handled successfully")
        
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("Starting Local Blob Trigger Tests...")
    test_blob_created()
    test_blob_deleted()
    print("\n" + "="*80)
    print("Tests Completed")
    print("="*80)

import logging
import azure.functions as func
import os
import sys
import json
from typing import Tuple

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

try:
    from utils.core.knowledgebase import KnowledgeBase
except ImportError as e:
    logging.error(f"Failed to import KnowledgeBase: {e}")
    raise

app = func.FunctionApp()

# ============ HELPER FUNCTIONS ============

def extract_blob_info_from_url(url: str) -> Tuple[str, str]:
    """
    Extracts container name and blob name from blob URL.
    
    Args:
        url (str): Full blob URL
        Example: https://account.blob.core.windows.net/container/folder/file.pdf
        
    Returns:
        Tuple[str, str]: (container_name, blob_name)
    """
    try:
        # Split URL: https://account.blob.core.windows.net/container/blob/path
        parts = url.split('/', 4)  # Split into max 5 parts
        if len(parts) >= 5:
            container = parts[3]
            blob_name = parts[4]
            return container, blob_name
        else:
            raise ValueError(f"Invalid blob URL format: {url}")
    except Exception as e:
        logging.error(f"Error extracting blob info from URL: {e}")
        raise

def construct_blob_id(container: str, blob_name: str) -> str:
    """
    Constructs a blob_id from container and blob_name.
    
    Args:
        container (str): Container name
        blob_name (str): Blob name/path
        
    Returns:
        str: blob_id in format "container/blob_name"
    """
    return f"{container}/{blob_name}"

def get_event_type(event_data: dict) -> str:
    """
    Extracts event type from Event Grid event.
    
    Args:
        event_data (dict): Event Grid event data
        
    Returns:
        str: Event type (e.g., 'Microsoft.Storage.BlobCreated')
    """
    return event_data.get('eventType', '')

def is_blob_created(event_type: str) -> bool:
    """Check if event is BlobCreated"""
    return event_type == 'Microsoft.Storage.BlobCreated'

def is_blob_updated(event_type: str) -> bool:
    """Check if event is BlobUpdated"""
    return event_type == 'Microsoft.Storage.BlobUpdated'

def is_blob_deleted(event_type: str) -> bool:
    """Check if event is BlobDeleted"""
    return event_type == 'Microsoft.Storage.BlobDeleted'

# ============ MAIN TRIGGER FUNCTION ============

@app.event_grid_trigger(arg_name="azevent")
def BlobTriggerFunction(azevent: func.EventGridEvent) -> None:
    """
    Azure Function triggered by Event Grid (Blob Storage events).
    
    ✔ Handles: BlobCreated, BlobUpdated, BlobDeleted
    ✔ Downloads blob on create/update (if available)
    ✔ Calls appropriate handler: __create, __update, or __delete
    
    Args:
        azevent (func.EventGridEvent): Event Grid event data
    """
    try:
        logging.info(f"Event received: {azevent.id}")
        logging.info(f"Event type: {azevent.event_type}")
        
        # Extract event data
        event_data = azevent.get_json()
        logging.info(f"Event data: {json.dumps(event_data, indent=2)}")
        
        # Validate event structure
        data = event_data.get('data', {})
        url = data.get('url', '')
        
        if not url:
            raise ValueError("Missing 'url' in event data")
        
        # Extract container and blob_name from URL
        container, blob_name = extract_blob_info_from_url(url)
        blob_id = construct_blob_id(container, blob_name)
        
        logging.info(f"Extracted: container={container}, blob_name={blob_name}, blob_id={blob_id}")
        
        # Initialize KnowledgeBase
        blob_connection_string = os.getenv('AZURE_STORAGE_CONNECTION_STRING')
        client_id = os.getenv('CLIENT_ID', 'default-client')
        subscription_id = os.getenv('SUBSCRIPTION_ID', 'default-subscription')
        
        if not blob_connection_string:
            raise ValueError("AZURE_STORAGE_CONNECTION_STRING environment variable not set")
        
        knowledge_base = KnowledgeBase(
            blob_connection_string=blob_connection_string,
            client_id=client_id,
            subscription_id=subscription_id
        )
        
        # Determine event type and call appropriate handler
        event_type = get_event_type(event_data)
        
        if is_blob_created(event_type):
            logging.info(f"Processing BlobCreated event for: {blob_id}")
            knowledge_base.handle_blob_event(event_data)
            
        elif is_blob_updated(event_type):
            logging.info(f"Processing BlobUpdated event for: {blob_id}")
            knowledge_base.handle_blob_event(event_data)
            
        elif is_blob_deleted(event_type):
            logging.info(f"Processing BlobDeleted event for: {blob_id}")
            # ✔ On delete, blob is already gone - just pass the event
            knowledge_base.handle_blob_event(event_data)
            
        else:
            logging.warning(f"Unknown event type: {event_type}")
            raise ValueError(f"Unsupported event type: {event_type}")
        
        logging.info(f"Event processed successfully: {azevent.id} (blob_id: {blob_id})")
        
    except ValueError as ve:
        logging.error(f"Validation error: {str(ve)}", exc_info=True)
        raise
    except Exception as e:
        logging.error(f"Error processing event: {str(e)}", exc_info=True)
        raise

# ============ TEST ENDPOINT ============

@app.http_trigger(route="test-blob-event", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def TestBlobEvent(req: func.HttpRequest) -> func.HttpResponse:
    """
    HTTP trigger for local testing of blob events.
    
    Accepts Event Grid event payload and processes it.
    """
    try:
        logging.info("TestBlobEvent called")
        blob_connection_string = os.getenv('AZURE_STORAGE_CONNECTION_STRING')
        client_id = os.getenv('CLIENT_ID', 'test-client')
        subscription_id = os.getenv('SUBSCRIPTION_ID', 'test-subscription')
        
        if not blob_connection_string:
            return func.HttpResponse("AZURE_STORAGE_CONNECTION_STRING env var not set", status_code=400)

        knowledge_base = KnowledgeBase(
            blob_connection_string=blob_connection_string,
            client_id=client_id,
            subscription_id=subscription_id
        )

        try:
            event_data = req.get_json()
        except Exception:
            return func.HttpResponse("Invalid JSON in request body", status_code=400)

        # Accept both a list of events (Event Grid delivery) or a single event
        if isinstance(event_data, list):
            for evt in event_data:
                logging.info(f"Processing event from list: {evt.get('eventType')}")
                knowledge_base.handle_blob_event(evt)
        elif isinstance(event_data, dict):
            logging.info(f"Processing single event: {event_data.get('eventType')}")
            knowledge_base.handle_blob_event(event_data)
        else:
            return func.HttpResponse("Unsupported payload - expected dict or list", status_code=400)

        return func.HttpResponse("Event processed successfully", status_code=200)
        
    except Exception as e:
        logging.error(f"Error in TestBlobEvent: {e}", exc_info=True)
        return func.HttpResponse(f"Error processing event: {str(e)}", status_code=500)

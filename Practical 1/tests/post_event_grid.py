import json
import requests
from datetime import datetime
import os

# ============ TEST EXAMPLES ============
# 
# BlobCreated:
#   python post_event_grid.py http://localhost:7071 Microsoft.Storage.BlobCreated test document.pdf
#
# BlobUpdated:
#   python post_event_grid.py http://localhost:7071 Microsoft.Storage.BlobUpdated test document.pdf
#
# BlobDeleted:
#   python post_event_grid.py http://localhost:7071 Microsoft.Storage.BlobDeleted test document.pdf
#

def build_event(event_type, container, file_path):
    """
    Build a mock Event Grid event matching Azure's actual format.
    
    When blob is created/updated/deleted, Event Grid sends:
    - eventType: Microsoft.Storage.BlobCreated | BlobUpdated | BlobDeleted
    - data.url: Full blob URL
    - data.fileName: Blob name
    - data.container: Container name
    
    From URL, we extract: blob_id = f"{container}/{file_path}"
    """
    return [{
        "topic": "/subscriptions/test/resourceGroups/test/providers/Microsoft.Storage/storageAccounts/teststorage",
        "subject": f"/blobServices/default/containers/{container}/blobs/{file_path}",
        "eventType": event_type,  # ← BlobCreated | BlobUpdated | BlobDeleted
        "eventTime": datetime.utcnow().isoformat() + "Z",
        "id": "test-event-id-" + datetime.utcnow().strftime("%Y%m%d%H%M%S"),
        "data": {
            "api": "PutBlob" if "Created" in event_type or "Updated" in event_type else "DeleteBlob",
            "url": f"http://127.0.0.1:10000/devstoreaccount1/{container}/{file_path}",
            "fileName": file_path,  # ← Blob name/path
            "container": container,  # ← Container name
            "contentType": "application/octet-stream",
            "contentLength": 12345,
            "blobType": "BlockBlob"
        },
        "dataVersion": "2",
        "metadataVersion": "1"
    }]

def post_to_test_endpoint(host_url, event):
    """
    POST to the test HTTP endpoint (simpler for local testing).
    """
    url = f"{host_url}/api/test-blob-event"
    headers = {"Content-Type": "application/json"}
    resp = requests.post(url, json=event, headers=headers)
    print(f"Status: {resp.status_code}")
    print(f"Response: {resp.text}")
    return resp.status_code == 200

def post_to_eventgrid_webhook(host_url, event):
    """
    POST to Event Grid webhook endpoint (official Azure Functions binding).
    """
    url = f"{host_url}/runtime/webhooks/EventGrid?functionName=BlobTriggerFunction"
    headers = {"Content-Type": "application/json", "aeg-event-type": "Notification"}
    resp = requests.post(url, json=event, headers=headers)
    print(f"Status: {resp.status_code}")
    print(f"Response: {resp.text}")
    return resp.status_code in [200, 202]

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 4:
        print("Usage: python post_event_grid.py <host_url> <event_type> <container> <file_path>")
        print("")
        print("Examples:")
        print("  python post_event_grid.py http://localhost:7071 Microsoft.Storage.BlobCreated test document.pdf")
        print("  python post_event_grid.py http://localhost:7071 Microsoft.Storage.BlobUpdated test document.pdf")
        print("  python post_event_grid.py http://localhost:7071 Microsoft.Storage.BlobDeleted test document.pdf")
        sys.exit(1)
    
    host = sys.argv[1]
    event_type = sys.argv[2]
    container = sys.argv[3]
    file_path = sys.argv[4]
    
    print(f"Building {event_type} event...")
    event = build_event(event_type, container, file_path)
    
    print(f"Event payload:")
    print(json.dumps(event, indent=2))
    print("")
    
    # Try the test endpoint first (easier for local development)
    print("Posting to test endpoint...")
    success = post_to_test_endpoint(host, event)
    
    if success:
        print("✓ Event processed successfully!")
    else:
        print("✗ Event processing failed!")
        sys.exit(1)

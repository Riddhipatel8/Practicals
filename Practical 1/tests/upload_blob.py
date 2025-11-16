import os
from azure.storage.blob import BlobServiceClient

# Usage:
# Set AZURE_STORAGE_CONNECTION_STRING to "UseDevelopmentStorage=true" for Azurite
# python upload_blob.py container_name blob_name content

def main(container_name, blob_name, content):
    conn_str = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    if not conn_str:
        raise RuntimeError("AZURE_STORAGE_CONNECTION_STRING not set")
    svc = BlobServiceClient.from_connection_string(conn_str)
    container_client = svc.get_container_client(container_name)
    try:
        container_client.create_container()
    except Exception:
        pass
    container_client.upload_blob(name=blob_name, data=content, overwrite=True)
    print(f"Uploaded {blob_name} to container {container_name}")

if __name__ == "__main__":
    import sys
    main(sys.argv[1], sys.argv[2], sys.argv[3].encode("utf-8"))

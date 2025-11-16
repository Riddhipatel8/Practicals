"""
Azure Blob Storage utilities.
"""

import os
from datetime import datetime, timedelta, timezone
from typing import Iterable
from azure.storage.blob import (
    generate_blob_sas,
    BlobSasPermissions,
    BlobServiceClient,
    ContainerClient,
    BlobClient,
    BlobProperties,
)

class BlobStorage:
    """
    A class for interacting with Azure Blob Storage services.

    Attributes:
        blob_service_client: The Azure BlobServiceClient instance used for blob operations.
    """

    def __init__(self, blob_service_client: BlobServiceClient):
        """
        Initializes the Blob Storage service client.

        Args:
            blob_service_client: An instance of Azure's BlobServiceClient to interact with blob storage.
        """
        self.blob_service_client = blob_service_client

    def container_client_exists(self, container_name: str) -> bool:
        """
        Checks if a container exists in Azure Blob Storage.

        Args:
            container_name (str): The name of the container to check.

        Returns:
            bool: True if the container exists, False otherwise.

        Raises:
            Exception: Propagates any exceptions raised during the operation.
        """
        try:
            container_client = self.blob_service_client.get_container_client(container_name)
            # Return whether the specified container exists
            return container_client.exists()
        except Exception as e:  # pylint: disable=broad-exception-raised
            # Propagate any exceptions encountered
            raise e

    def get_container_client(self, container_name: str, create_if_not_exists: bool = False) -> ContainerClient:
        """
        Retrieves a container client for the specified container name.
        If the container exists, returns its client. If the container does not exist and
        `create_if_not_exists` is True, creates the container and returns its client.
        If the container does not exist and `create_if_not_exists` is False, returns None.
        Args:
            container_name (str): The name of the container to retrieve or create.
            create_if_not_exists (bool, optional): Whether to create the container if it does not exist. Defaults to False.

        Returns:
            ContainerClient: The container client instance if found or created.

        Raises:
            Exception: If the container does not exist and `create_if_not_exists` is False.
        """
        try:
            # Validate and sanitize the container name
            if (
                not container_name.islower()
                or not container_name.isalnum()
                or len(container_name) < 3
                or len(container_name) > 63
            ):
                raise ValueError(
                    "Invalid container name. Must be lowercase, alphanumeric, and between 3-63 characters."
                )

            # Get the container client for the specified container name
            container_client = self.blob_service_client.get_container_client(container_name)

            if container_client.exists():
                # Do nothing if the container exists
                pass
            elif create_if_not_exists:
                # Create the container if it does not exist
                container_client = self.blob_service_client.create_container(container_name)
            else:
                # Set container_client to None if the container does not exist and creation is not requested
                raise Exception("Container does not exist")  # pylint: disable=broad-exception-raised

            # Return the container client (or None)
            return container_client
        except Exception as e:  # pylint: disable=broad-exception-raised
            # Propagate any exceptions encountered
            raise e

    def blob_client_exists(self, container_name: str, blob_name: str) -> bool:
        """
        Checks if a blob exists in the specified container.

        Args:
            container_name (str): Name of the container to check.
            blob_name (str): Name of the blob to check.

        Returns:
            bool: True if the blob exists, False otherwise.

        Raises:
            Exception: Propagates any exceptions raised during the operation.
        """
        try:
            # Get the blob client for the specified container and blob
            blob_client = self.blob_service_client.get_blob_client(container=container_name, blob=blob_name)
            # Return whether the specified blob exists
            return blob_client.exists()

        except Exception as e:  # pylint: disable=broad-exception-raised
            # Propagate any exceptions encountered
            raise e

    def get_blob_client(self, container_name: str, blob_name: str, create_if_not_exists: bool = False) -> BlobClient:
        """
        Retrieves the BlobClient for a specified blob if it exists.

        Args:
            container_name (str): Name of the container containing the blob.
            blob_name (str): Name of the blob to retrieve.
            create_if_not_exists (bool, optional): Whether to create the blob if it does not exist. Defaults to False.

        Returns:
            BlobClient: The BlobClient instance if the blob exists.

        Raises:
            Exception: If the blob does not exist.
        """
        try:
            # Get the blob client for the specified container and blob
            blob_client = self.blob_service_client.get_blob_client(container=container_name, blob=blob_name)
            if blob_client.exists():
                pass
            elif create_if_not_exists:
                pass
            else:
                raise Exception("Blob does not exist")  # pylint: disable=broad-exception-raised
            # Return the blob client instance
            return blob_client
        except Exception as e:  # pylint: disable=broad-exception-raised
            # Propagate any exceptions encountered
            raise e

    def get_public_url(self, container_name: str, blob_name: str) -> str:
        """
        Retrieves the public URL of a blob if it exists.

        Args:
            container_name (str): Name of the container containing the blob.
            blob_name (str): Name of the blob to generate the URL for.

        Returns:
            str: Public URL of the blob.

        Raises:
            Exception: If the blob does not exist or any other error occurs.
        """
        try:
            # Check if the blob exists and get its client
            blob_client = self.get_blob_client(container_name, blob_name)
            # Get the permanent public URL (no SAS token needed)
            public_url = blob_client.url
            # Return the permanent public URL for the blob
            return public_url

        except Exception as e:  # pylint: disable=broad-exception-raised
            # Propagate any exceptions encountered
            raise e

    def upload_bytes(self, container_name: str, blob_name: str, data: bytes, content_type: str) -> str:
        """
        Uploads byte data to a blob.

        Args:
            container_name (str): Name of the container to upload to.
            blob_name (str): Name of the blob to upload to.
            data (bytes): Byte data to upload.
            content_type (str): MIME type of the data.

        Returns:
            str: Public URL of the uploaded blob.

        Raises:
            Exception: If the container does not exist or any other error occurs.
        """

        try:
            # Initialize Return Value
            public_url = None

            # Upload if the container exists
            container_client_exists = self.container_client_exists(container_name)
            if container_client_exists:
                # While uploading doesn't need to care about existence of blob
                blob_client = self.get_blob_client(container_name, blob_name, create_if_not_exists=True)
                # Upload bytes (overwrite if already exists)
                blob_client.upload_blob(data, overwrite=True, content_type=content_type)

                public_url = self.get_public_url(container_name, blob_name)
            else:
                raise Exception("Container does not exist")  # pylint: disable=broad-exception-raised

            # Return the public URL of the uploaded blob
            return public_url
        except Exception as e:  # pylint: disable=broad-exception-raised
            raise e

    def upload_file(self, local_file_path: str, container_name: str, blob_name: str) -> str:
        """
        Uploads a local file to a blob.

        Args:
            local_file_path (str): Path to the local file to upload.
            container_name (str): Name of the container to upload to.
            blob_name (str): Name of the blob to upload to.

        Returns:
            str: Public URL of the uploaded file.

        Raises:
            Exception: If the local file or container does not exist, or any other error occurs.
        """
        try:
            # Check if the local file exists
            if not os.path.isfile(local_file_path):
                raise Exception("Local file does not exist")  # pylint: disable=broad-exception-raised

            # Set the blob_name to file's base name if not provided
            if not blob_name:
                blob_name = os.path.basename(local_file_path)

            # Upload if the container exists
            container_client_exists = self.container_client_exists(container_name)
            if container_client_exists:
                # While uploading doesn't need to care about existence of blob
                blob_client = self.get_blob_client(container_name, blob_name, create_if_not_exists=True)

                # Upload file to blob as bytes
                with open(local_file_path, "rb") as file_data:
                    blob_client.upload_blob(file_data, overwrite=True)

                # Generate permanent public URL (no SAS token needed for public containers)
                public_url = self.get_public_url(container_name, blob_name)

                # Return the public URL of the uploaded file
                return public_url
            # Container does not exist
            raise Exception("Container does not exist")  # pylint: disable=broad-exception-raised

        except Exception as e:  # pylint: disable=broad-exception-raised
            raise e

    def list_blobs(self, container_name: str) -> Iterable[BlobProperties]:
        """
        Lists all blobs in the specified container.

        Args:
            container_name (str): The name of the container to list blobs from.

        Returns:
            Iterable: An iterable of BlobProperties for the blobs in the container.

        Raises:
            Exception: If the container does not exist or any other error occurs.
        """
        try:
            # Get the container client
            container_client = self.get_container_client(container_name)
            # Get the list of blobs in the container
            blobs = container_client.list_blobs()
            # Return an iterable of blobs in the container
            return blobs
        except Exception as e:  # pylint: disable=broad-exception-raised
            raise e

    def download_blob(self, local_dir: str, container_name: str, blob_name: str) -> bool:
        """
        Downloads a blob to a local directory.

        Args:
            local_dir (str): Local directory to save the downloaded blob.
            container_name (str): Name of the container containing the blob.
            blob_name (str): Name of the blob to download.

        Returns:
            bool: True if the download was successful.

        Raises:
            Exception: If the local directory does not exist, the blob does not exist, or any other error occurs.
        """
        try:
            # Check if the local directory exists
            if not os.path.exists(local_dir):
                raise Exception("Local directory does not exist")  # pylint: disable=broad-exception-raised

            # Get the blob client
            blob_client = self.get_blob_client(container_name, blob_name)

            # Construct the local file path
            local_file_path = os.path.join(local_dir, os.path.basename(blob_name))

            # Download the blob and write to local file
            with open(local_file_path, "wb") as file:
                blob_data = blob_client.download_blob()
                file.write(blob_data.readall())

            # Return True to indicate the download was successful
            return True
        except Exception as e:  # pylint: disable=broad-exception-raised
            # Propagate any exceptions encountered
            raise e

    def delete_blob(self, container_name: str, blob_name: str) -> bool:
        """
        Deletes a specified blob from a container.

        Args:
            container_name (str): The name of the container containing the blob.
            blob_name (str): The name of the blob to delete.

        Returns:
            bool: True if the blob was successfully deleted.

        Raises:
            Exception: If the blob does not exist or any other error occurs.
        """

        try:
            # Get the blob client to delete
            blob_client = self.get_blob_client(container_name=container_name, blob_name=blob_name)
            # Delete the blob
            blob_client.delete_blob()

            # Return True to indicate the blob was deleted
            return True
        except Exception as e:  # pylint: disable=broad-exception-raised
            # Propagate any exceptions encountered
            raise e

    def generate_blob_sas_token(self, container_name: str, blob_name: str, expiry_hours: int = 1, permissions: str = "r") -> str:
        """
        Generates a SAS token for a blob.

        Args:
            container_name (str): Name of the container containing the blob.
            blob_name (str): Name of the blob to generate the SAS token for.
            expiry_hours (int, optional): Expiry time in hours for the SAS token. Defaults to 1 hour.
            permissions (str, optional): Permissions for the SAS token (e.g., 'r' for read). Defaults to 'r'.

        Returns:
            str: SAS token URL for the blob.

        Raises:
            Exception: If any error occurs during the operation.
        """
        try:
            # Generate a SAS token for the specified blob with the given permissions and expiry
            sas_token = generate_blob_sas(
                account_name=self.blob_service_client.account_name,
                container_name=container_name,
                blob_name=blob_name,
                account_key=self.blob_service_client.credential.account_key,
                # Set permissions based on the provided string (e.g., 'r', 'w', 'd')
                permission=BlobSasPermissions(
                    read="r" in permissions,
                    write="w" in permissions,
                    delete="d" in permissions
                ),
                # Set the expiry time for the SAS token
                expiry=datetime.now(timezone.utc) + timedelta(hours=expiry_hours)
            )
            # Construct the full blob URL with the SAS token appended as a query parameter
            blob_url = f"{self.blob_service_client.primary_endpoint}/{container_name}/{blob_name}?{sas_token}"

            # Return the blob URL with SAS token appended
            return blob_url
        except Exception as e:  # pylint: disable=broad-exception-raised
            raise e

    def copy_blob(self, source_container: str, source_blob_name: str, dest_container: str, dest_blob_name: str) -> bool:
        """
        Copies a blob from one container to another.

        Args:
            source_container (str): Name of the source container.
            source_blob_name (str): Name of the source blob.
            dest_container (str): Name of the destination container.
            dest_blob_name (str): Name of the destination blob.

        Returns:
            bool: True if the copy was successful.

        Raises:
            Exception: If the source blob does not exist or any other error occurs.
        """
        try:
            # Get the BlobClient for the source blob
            source_blob_client = self.get_blob_client(source_container, source_blob_name)

            # Get the BlobClient for the destination blob
            dest_blob_client = self.get_blob_client(dest_container, dest_blob_name)

            # Start the copy operation from the source blob's URL to the destination blob
            dest_blob_client.start_copy_from_url(source_blob_client.url)

            # Return True to indicate the copy was started successfully
            return True
        except Exception as e:  # pylint: disable=broad-exception-raised
            raise e

    def delete_container(self, container_name: str) -> bool:
        """
        Deletes a container and all its blobs.

        Args:
            container_name (str): Name of the container to delete.

        Returns:
            bool: True if the container was successfully deleted.

        Raises:
            Exception: If the container does not exist or any other error occurs.
        """
        try:
            # Get Container Client to delete
            container_client = self.get_container_client(container_name)
            # Delete the container
            container_client.delete_container()

            # Return True to indicate the container was deleted
            return True
        except Exception as e:  # pylint: disable=broad-exception-raised
            raise e
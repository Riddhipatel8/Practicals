"""Caching utilities for in-memory and persisted caches.

Provides simple helpers to store and retrieve cached data used across the
application. Functions should include Google-style docstrings describing
Args, Returns, and Raises.

Raises:
    RuntimeError: If the cache backend is not available or misconfigured.
"""
import os
import time
import faiss
import pandas as pd
from app.app import App
from config.constants import Constants

LOGGER_NAME = "#cache"

class CacheService:
    """
    Handles all caching operations including FAISS index caching and Azure
    client pooling.

    Attributes:
        _index_cache (dict): Cache for FAISS indices and metadata.
        _client_pool (dict): Cache for Azure OpenAI clients (embedding/chat).
    """

    def __init__(self):
        """
        Initializes the CacheService with empty caches for indices and Azure
        clients.

        Args:
            None

        Raises:
            RuntimeError: If initialization fails due to an unexpected error.
        """
        try:
            # {(container, conn_str): {"index": idx, "last_check": t,
            # "etag_index": str, "etag_csv": str, "metadata": df}}
            self._index_cache = {}
            self._client_pool = {}
        except Exception as e:
            App.logger.error(LOGGER_NAME, f"Error in CacheService.__init__: {e}")
            raise

    def get_azure_client(self, client_type="embedding"):
        """
        Returns a cached Azure OpenAI client for embeddings or chat.

        Args:
            client_type (str): The type of client to retrieve. Defaults to
                               "embedding".

        Returns:
            object: The cached Azure OpenAI client instance.

        Raises:
            RuntimeError: If the Azure client cannot be retrieved or created.
        """
        try:
            App.logger.debug(LOGGER_NAME, f"Getting Azure client for type: {client_type}")
            if client_type not in self._client_pool:
                if client_type == Constants.Cache.EMBEDDING:
                    self._client_pool[client_type] = App.embedding
                else:
                    self._client_pool[client_type] = App.llm
            return self._client_pool[client_type]
        except Exception as e:
            App.logger.error(LOGGER_NAME, f"Error in get_azure_client: {e}")
            raise

    def load_merged_index_and_metadata(self, container, blob_storage, client_id):
        """
        Loads FAISS index and metadata CSV from blob storage with caching and
        etag validation.

        Args:
            container (str): Name of the blob container for index and metadata.
            blob_storage: The blob storage helper instance providing get_blob_client().
            client_id (str): The client identifier used to build local paths.

        Returns:
            tuple: (faiss.Index, pandas.DataFrame) A tuple containing the loaded
                FAISS index and the metadata dataframe.

        Raises:
            FileNotFoundError: If the index or CSV blobs are not found or downloads fail.
            IOError: If there is an error writing the downloaded files to disk.
            RuntimeError: For other errors during blob access, index loading, or CSV parsing.
        """
        try:
            cache_key = (container, blob_storage)
            now = time.time()
            entry = self._index_cache.get(cache_key)

            if entry and (now - entry["last_check"] < Constants.Cache.TTL):
                App.logger.info(LOGGER_NAME, f"Cache hit for index/metadata: {cache_key}")
                return entry["index"], entry["metadata"]

            # Retrieve blob clients for the index and metadata CSV
            index_blob = blob_storage.get_blob_client(
                container,
                Constants.FileSystem.INDEX_FILE_NAME,
                create_if_not_exists=True,
            )
            csv_blob = blob_storage.get_blob_client(
                container,
                Constants.FileSystem.CSV_FILE_NAME,
                create_if_not_exists=True,
            )

            # Fetch etags for validation
            etag_index = index_blob.get_blob_properties().etag
            etag_csv = csv_blob.get_blob_properties().etag
            App.logger.debug(LOGGER_NAME, f"Fetched etags: index={etag_index}, csv={etag_csv}")

            if entry and entry.get("etag_index") == etag_index and entry.get("etag_csv") == etag_csv:
                entry["last_check"] = now
                App.logger.info(LOGGER_NAME, f"Etags unchanged, returning cached index/metadata for {cache_key}")
                return entry["index"], entry["metadata"]

            # Ensure the directory for downloaded files exists
            loaded_index_path = os.path.join(
                Constants.FileSystem.CHECKPOINT_DIR_NAME, client_id,
                Constants.FileSystem.LOADED_INDEX_DIR_NAME,
            )
            os.makedirs(loaded_index_path, exist_ok=True)
            index_path = os.path.join(loaded_index_path, Constants.FileSystem.MERGED_INDEX_FILE_NAME)
            csv_path = os.path.join(loaded_index_path, Constants.FileSystem.MERGED_CSV_FILE_NAME)

            # Download the index and metadata blobs to local paths
            with open(index_path, "wb") as f:
                f.write(index_blob.download_blob().readall())
            with open(csv_path, "wb") as f:
                f.write(csv_blob.download_blob().readall())
            App.logger.debug(LOGGER_NAME, f"Downloaded index and csv blobs to {Constants.FileSystem.LOADED_INDEX_DIR_NAME}")

            # Load the FAISS index and metadata CSV
            idx = faiss.read_index(index_path)
            md = pd.read_csv(csv_path)
            
            # Ensure category column exists for backward compatibility
            if "category" not in md.columns:
                md["category"] = None
                
            App.logger.debug(LOGGER_NAME, "Loaded FAISS index and metadata CSV.")

            # Cache the loaded data
            self._index_cache[cache_key] = {
                "index": idx,
                "metadata": md,
                "etag_index": etag_index,
                "etag_csv": etag_csv,
                "last_check": now,
            }
            App.logger.info(LOGGER_NAME, f"Index/metadata loaded and cached for {cache_key}")
            return idx, md
        except Exception as e:
            App.logger.error(LOGGER_NAME, f"Error in load_merged_index_and_metadata: {e}")
            raise

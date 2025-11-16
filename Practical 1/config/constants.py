"""Application constants and environment handling.

This module centralizes application-wide constant values grouped under the
Constants class and its nested classes. It also conditionally loads a local
.env file when the ENV environment variable is set to "LOCAL" to support
local development.

Raises:
    EnvironmentError: If ENV == "LOCAL" and the 'python-dotenv' package is not
        installed, the attempt to import and call load_dotenv() will fail.
"""

import os

# Load local .env only when running locally.
# We do this because the webapp hosting environment doesn't support python-dotenv / load_dotenv(),
if os.getenv("ENV") == "LOCAL":
    # so only load .env files when ENV == "LOCAL".
    from dotenv import load_dotenv
    # Loads the environment variables from a .env file for local development
    load_dotenv()

class Constants: #pylint: disable=too-few-public-methods
    """
    This class holds constant values used throughout the application,
    grouped logically under nested classes.
    """

    class Cache: #pylint: disable=too-few-public-methods
        """Cache and retrieval settings."""
        EMBEDDING = "embedding"
        TTL = 300  # TTL for cached responses in seconds (5 minutes)

    class Endpoints: #pylint: disable=too-few-public-methods
        """API endpoint paths."""
        BUILD_KNOWLEDGEBASE_INSERT = "/build-knowledgebase_insert"
        BUILD_KNOWLEDGEBASE_UPDATE = "/build-knowledgebase_update"
        BUILD_KNOWLEDGEBASE_RENAME = "/build-knowledgebase_rename"
        DELETE = "/delete"
        QUERY = "/Query"

    class FileSystem: #pylint: disable=too-few-public-methods
        """File system locations (relative to project root)."""
        CHECKPOINT_DIR_NAME = "checkpoints"  # Directory for all checkpoints
        CSV_FILE_NAME = "Knowledge_based_model.csv"  # Filename for exported CSV data
        DOCS_DIR_NAME = "docs"  # Directory for processed/converted documents
        IMAGE_DIR_NAME = "images"  # Directory to store image assets
        INDEX_FILE_NAME = "Knowledge_based_model.index"  # Filename for persisted index blob
        LOADED_INDEX_DIR_NAME = "loaded_index"  # Directory/location for index files
        LOG_FILE_NAME = "app.log"  # Log file name
        MERGED_CSV_FILE_NAME = "merged.csv"  # Filename for merged CSV
        MERGED_INDEX_DIR_NAME = "merged_index_files"  # Directory for merged index files
        MERGED_INDEX_FILE_NAME = "merged.index"  # Filename for merged index
        SOURCE_FILE_DIR_NAME = "source_files"  # Directory for original source files
        VECTOR_DIR_NAME = "generated_vectors"  # Directory to store intermediate data vectors

    class HTTPStatus: #pylint: disable=too-few-public-methods
        """HTTP status codes."""
        INTERNAL_SERVER_ERROR = 500  # Generic server-side error
        FORBIDDEN = 403  # Authenticated but not permitted
        NOT_FOUND = 404  # Resource not found
        OK = 200  # Successful request
        UNAUTHORIZED = 401  # Authentication required or failed

    class LLM: #pylint: disable=too-few-public-methods
        """LLM model settings."""
        AZURE_DEPLOYMENT_NAME = os.environ.get("AZURE_LLM_DEPLOYMENT_NAME") # LLM deployment name

    class RequestNames: #pylint: disable=too-few-public-methods
        """Request type names."""
        EMBEDDING = "EMBEDDING"
        QUERY = "QUERY"
        RENAME = "RENAME"
        DELETE = "DELETE"

    class Status: #pylint: disable=too-few-public-methods
        """Application status codes."""
        ERROR = "error"
        FAILED = "failed"
        FILE_NOT_FOUND = "file_not_found"
        HEALTHY = "healthy"
        SUCCESS = "success"
        VECTOR_DELETED = "vector deleted"

    class StoredProcedures: #pylint: disable=too-few-public-methods
        """Stored procedure names."""
        GET_FILE_ID_BY_FILE_NAME = "GetFileIdByFileName"
        GET_FILE_NAME_BY_FILE_ID = "GetFileNameByFileId"
        LOG_REQUEST = "LogRequest"
        ADD_NEW_FILE = "AddNewFile"
        RENAME_FILE = "RenameFile"
        DELETE_FILE = "DeleteFile"
        UPDATE_FILE = "UpdateFile"
        VALIDATE_CLIENT_AND_SUBSCRIPTION = "ValidateClientAndSubscription"
        GET_CLIENT_EMAIL_BY_CLIENT_ID = "GetClientEmailByClientId"

    class Vector: #pylint: disable=too-few-public-methods
        """Embedding/index configuration."""
        CHUNK_OVERLAP = 400  # Overlap between text chunks for embedding
        CHUNK_SIZE = 1200  # Size of text chunks for embedding
        DIMENSION = 1536  # Embedding vector dimensionality used by the model
        EMBEDDING_MODEL = os.environ.get("AZURE_EMBEDDING_MODEL")  # Embedding model name/deployment
        TOP_K = 10  # Number of top search/retrieval results to return

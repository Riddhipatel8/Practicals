"""Application container module.

This module defines the App class which centralizes shared, process-wide
utilities and resources used across the application.

The docstrings follow the Google style with an Attributes and Raises section
where applicable.
"""

import os
from langchain_openai import AzureOpenAIEmbeddings
from openai import AzureOpenAI
from ref.common.file_operations.docx import Docx
from ref.common.file_operations.excel import Excel
from ref.common.file_operations.pdf import PDF
from ref.common.logger import Logger
from ref.common.ragging import Ragging
from ref.common.sqldata import SQLData
from ref.common.mail import Mail
from config.constants import Constants


class App:  # pylint: disable=too-few-public-methods
    """Centralized application container for shared, process-wide utilities and resources.

    Attributes:
        docx_processor (Docx): Processor for extracting content and metadata from .docx files.
        embedding (AzureOpenAIEmbeddings): Azure OpenAI embeddings client used for vectorizing
            documents and queries across the application.
        excel_processor (Excel): Processor responsible for extracting Excel workbooks and CSVs.
        llm (AzureOpenAI): Azure OpenAI LLM client used for content generation.
        build_type (str | None): Build type read from the BUILD_TYPE environment variable.
        logger (Logger): Logger instance configured for file and stream logging.
        ragging (Ragging): RAG helper that manages embedding index paths and vector dimensionality
            for similarity search.
        sqlData (SQLData): Shared database access wrapper for DB interactions.
        pdf_processor (PDF): Processor for extracting content and metadata from PDF documents.

    Raises:
        EnvironmentError: If required environment variables for Azure services or the database
            are not set, initialization of the corresponding client may fail at import time.
    """

    # - docx_processor: Responsible for extracting content and metadata from .docx files.
    docx_processor = Docx()

    # embedding: Azure OpenAI embeddings client. Used for vectorizing documents.
    embedding = AzureOpenAIEmbeddings(
        azure_endpoint=os.environ.get("AZURE_EMBEDDING_ENDPOINT"),
        api_key=os.environ.get("AZURE_EMBEDDING_API_KEY"),
        api_version=os.environ.get("AZURE_EMBEDDING_API_VERSION"),
        azure_deployment=os.environ.get("AZURE_EMBEDDING_MODEL")
    )

    # - excel_processor: Responsible for extracting full Excel workbooks and CSVs.
    excel_processor = Excel()

    # - llm: Azure OpenAI LLM client used for content generation.
    llm = AzureOpenAI(
        azure_endpoint=os.environ.get("AZURE_LLM_ENDPOINT"),
        api_key=os.environ.get("AZURE_LLM_API_KEY"),
        api_version=os.environ.get("AZURE_LLM_API_VERSION"),
    )

    # Logger instance to avoid creating multiple, inconsistent loggers across modules.
    # Use file + stream logging to capture persistent traces and real-time console output.
    # The build_type is read from the 'BUILD_TYPE' environment variable.
    build_type = os.environ.get("BUILD_TYPE")
    logger = Logger.create_logger(log_file=Constants.FileSystem.LOG_FILE_NAME,
                                  file_log=True, stream_log=True, build_type=build_type)
    # - ragging: RAG (retrieval-augmented generation) helper that manages
    #   the embedding index paths and vector dimensionality for similarity search.
    ragging = Ragging(
        model=embedding,
        dim=Constants.Vector.DIMENSION
    )
    # - sqlData: Shared database access wrapper.
    sqlData = SQLData(
        driver=os.environ.get("DB_DRIVER"),
        server=os.environ.get("DB_SERVER"),
        name=os.environ.get("DB_NAME"),
        user=os.environ.get("DB_USER"),
        password=os.environ.get("DB_PASSWORD")
    )
    # - pdf_processor: Responsible for extracting Content and metadata from PDF documents.
    pdf_processor = PDF()

    mail = Mail(
        sender_email=os.environ.get("SENDER_EMAIL"),
        client_id=os.environ.get("CLIENT_ID"),  # From Azure AD app registration
        client_secret=os.environ.get("CLIENT_SECRET"),  # From Azure AD app registration
        tenant_id=os.environ.get("TENANT_ID"),
    )

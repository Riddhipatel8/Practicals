"""
LangSmith integration for request tracing and observability.

This module provides utilities for tracing RAG operations through LangSmith,
including embeddings, vector searches, and LLM calls.
"""

import os
from typing import Optional, Dict, Any
from langsmith import traceable
from langsmith.client import Client as LangSmithClient
from app.app import App

LOGGER_NAME = "#langsmith_tracer"


class LangSmithTracer:
    """
    Wrapper for LangSmith tracing functionality.
    
    Provides decorators and context managers for tracing RAG operations.
    """

    def __init__(self, enabled: bool = True):
        """
        Initialize LangSmith tracer.

        Args:
            enabled (bool): Whether LangSmith tracing is enabled.
                           Reads from LANGSMITH_ENABLED env var if not provided.
        """
        self.enabled = enabled and os.getenv("LANGSMITH_ENABLED", "false").lower() == "true"
        self.api_key = os.getenv("LANGSMITH_API_KEY", "")
        self.project = os.getenv("LANGSMITH_PROJECT", "rag_pipeline")
        
        if self.enabled and self.api_key:
            try:
                self.client = LangSmithClient(api_key=self.api_key)
                App.logger.info(LOGGER_NAME, f"LangSmith tracer initialized for project: {self.project}")
            except Exception as e:
                App.logger.warning(LOGGER_NAME, f"Failed to initialize LangSmith: {e}")
                self.enabled = False
        else:
            self.client = None
            App.logger.debug(LOGGER_NAME, "LangSmith tracing disabled")

    def trace_embedding_generation(self, func):
        """
        Decorator to trace embedding generation operations.

        Args:
            func: Function to be traced.

        Returns:
            Wrapped function with tracing.
        """
        if not self.enabled:
            return func

        @traceable(
            name="embedding_generation",
            project_name=self.project,
            tags=["embedding", "rag"]
        )
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)
            return result
        return wrapper

    def trace_vector_search(self, func):
        """
        Decorator to trace FAISS vector search operations.

        Args:
            func: Function to be traced.

        Returns:
            Wrapped function with tracing.
        """
        if not self.enabled:
            return func

        @traceable(
            name="vector_search",
            project_name=self.project,
            tags=["vector_search", "faiss", "rag"]
        )
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)
            return result
        return wrapper

    def trace_llm_call(self, func):
        """
        Decorator to trace LLM completion calls.

        Args:
            func: Function to be traced.

        Returns:
            Wrapped function with tracing.
        """
        if not self.enabled:
            return func

        @traceable(
            name="llm_completion",
            project_name=self.project,
            tags=["llm", "chat", "rag"]
        )
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)
            return result
        return wrapper

    def trace_blob_event(self, func):
        """
        Decorator to trace blob storage event processing.

        Args:
            func: Function to be traced.

        Returns:
            Wrapped function with tracing.
        """
        if not self.enabled:
            return func

        @traceable(
            name="blob_event_processing",
            project_name=self.project,
            tags=["blob", "event_grid", "storage"]
        )
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)
            return result
        return wrapper

    def log_event(self, event_name: str, metadata: Dict[str, Any]):
        """
        Log a custom event to LangSmith.

        Args:
            event_name (str): Name of the event.
            metadata (dict): Event metadata.
        """
        if not self.enabled or not self.client:
            return

        try:
            self.client.create_run(
                name=event_name,
                run_type="chain",
                project_name=self.project,
                metadata=metadata,
                tags=[event_name]
            )
        except Exception as e:
            App.logger.warning(LOGGER_NAME, f"Failed to log event to LangSmith: {e}")

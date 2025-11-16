"""
Structured logging utilities for JSON-formatted logs with contextual information.

Provides structured logging for better parsing and analytics.
"""

import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional
from app.app import App

LOGGER_NAME = "#structured_logger"


class StructuredLogger:
    """
    Provides structured logging in JSON format for better analytics and monitoring.
    """

    def __init__(self, logger_instance=None):
        """
        Initialize structured logger.

        Args:
            logger_instance: Existing logger instance to wrap.
        """
        self.logger = logger_instance or App.logger

    @staticmethod
    def _create_log_entry(
        level: str,
        message: str,
        component: str,
        **metadata
    ) -> Dict[str, Any]:
        """
        Create a structured log entry.

        Args:
            level (str): Log level (INFO, WARNING, ERROR, DEBUG).
            message (str): Log message.
            component (str): Component name.
            **metadata: Additional metadata fields.

        Returns:
            dict: Structured log entry.
        """
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "level": level,
            "message": message,
            "component": component,
            **metadata
        }

    def log_file_operation(
        self,
        operation: str,  # create, update, delete
        file_id: str,
        file_name: str,
        status: str,  # success, failed
        blob_id: Optional[str] = None,
        category: Optional[str] = None,
        error: Optional[str] = None,
        duration_ms: Optional[float] = None,
    ):
        """
        Log file operation event.

        Args:
            operation (str): Type of operation.
            file_id (str): File identifier.
            file_name (str): File name.
            status (str): Operation status.
            blob_id (str, optional): Blob identifier.
            category (str, optional): File category.
            error (str, optional): Error message if failed.
            duration_ms (float, optional): Operation duration in milliseconds.
        """
        entry = self._create_log_entry(
            level="INFO" if status == "success" else "ERROR",
            message=f"File {operation} operation {status}",
            component="blob_event_handler",
            operation=operation,
            file_id=file_id,
            file_name=file_name,
            blob_id=blob_id,
            category=category,
            status=status,
            error=error,
            duration_ms=duration_ms
        )
        self.logger.info(LOGGER_NAME, json.dumps(entry))

    def log_query_operation(
        self,
        query: str,
        status: str,
        answer_length: Optional[int] = None,
        input_tokens: Optional[int] = None,
        output_tokens: Optional[int] = None,
        embedding_tokens: Optional[int] = None,
        category: Optional[str] = None,
        retrieved_chunks: Optional[int] = None,
        error: Optional[str] = None,
        duration_ms: Optional[float] = None,
    ):
        """
        Log query operation event.

        Args:
            query (str): User query.
            status (str): Operation status.
            answer_length (int, optional): Length of answer.
            input_tokens (int, optional): Input tokens used.
            output_tokens (int, optional): Output tokens used.
            embedding_tokens (int, optional): Embedding tokens used.
            category (str, optional): Filter category used.
            retrieved_chunks (int, optional): Number of chunks retrieved.
            error (str, optional): Error message if failed.
            duration_ms (float, optional): Operation duration.
        """
        entry = self._create_log_entry(
            level="INFO" if status == "success" else "ERROR",
            message=f"Query operation {status}",
            component="query_handler",
            query=query[:100],  # Truncate for logging
            status=status,
            answer_length=answer_length,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            embedding_tokens=embedding_tokens,
            total_tokens=sum(filter(None, [input_tokens, output_tokens, embedding_tokens])),
            category=category,
            retrieved_chunks=retrieved_chunks,
            error=error,
            duration_ms=duration_ms
        )
        self.logger.info(LOGGER_NAME, json.dumps(entry))

    def log_vector_operation(
        self,
        operation: str,  # encode, search, merge
        status: str,
        num_vectors: Optional[int] = None,
        dimension: Optional[int] = None,
        search_k: Optional[int] = None,
        error: Optional[str] = None,
        duration_ms: Optional[float] = None,
    ):
        """
        Log vector operation event.

        Args:
            operation (str): Type of vector operation.
            status (str): Operation status.
            num_vectors (int, optional): Number of vectors processed.
            dimension (int, optional): Vector dimension.
            search_k (int, optional): Number of search results.
            error (str, optional): Error message if failed.
            duration_ms (float, optional): Operation duration.
        """
        entry = self._create_log_entry(
            level="INFO" if status == "success" else "ERROR",
            message=f"Vector {operation} {status}",
            component="vector_operations",
            operation=operation,
            status=status,
            num_vectors=num_vectors,
            dimension=dimension,
            search_k=search_k,
            error=error,
            duration_ms=duration_ms
        )
        self.logger.info(LOGGER_NAME, json.dumps(entry))

    def log_error(
        self,
        component: str,
        error_message: str,
        error_type: str,
        context: Optional[Dict[str, Any]] = None,
    ):
        """
        Log error event with full context.

        Args:
            component (str): Component where error occurred.
            error_message (str): Error message.
            error_type (str): Type of error (ValueError, RuntimeError, etc.).
            context (dict, optional): Contextual information.
        """
        entry = self._create_log_entry(
            level="ERROR",
            message=f"Error in {component}",
            component=component,
            error_message=error_message,
            error_type=error_type,
            context=context or {}
        )
        self.logger.error(LOGGER_NAME, json.dumps(entry))

    def log_summarization_operation(
        self,
        query: str,
        status: str,
        chunks_retrieved: int,
        summary_length: int,
        key_points_count: int,
        input_tokens: int = 0,
        output_tokens: int = 0,
        category: str = None,
        error: str = None,
        duration_ms: float = None,
    ):
        """
        Log summarization operation event.

        Args:
            query (str): User query.
            status (str): Operation status.
            chunks_retrieved (int): Number of chunks retrieved.
            summary_length (int): Length of generated summary.
            key_points_count (int): Number of key points extracted.
            input_tokens (int, optional): Input tokens used.
            output_tokens (int, optional): Output tokens used.
            category (str, optional): File category.
            error (str, optional): Error message if failed.
            duration_ms (float, optional): Operation duration.
        """
        entry = self._create_log_entry(
            level="INFO" if status == "success" else "ERROR",
            message=f"Summarization operation {status}",
            component="summarization_handler",
            query=query[:100],
            status=status,
            chunks_retrieved=chunks_retrieved,
            summary_length=summary_length,
            key_points_count=key_points_count,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
            category=category,
            error=error,
            duration_ms=duration_ms
        )
        self.logger.info(LOGGER_NAME, json.dumps(entry))

    def log_workflow_execution(
        self,
        workflow_type: str,
        status: str,
        duration_seconds: float,
        tokens_total: int,
        chunks_retrieved: int,
        error: str = None,
    ):
        """
        Log workflow execution event.

        Args:
            workflow_type (str): Type of workflow executed.
            status (str): Workflow status.
            duration_seconds (float): Execution duration.
            tokens_total (int): Total tokens used.
            chunks_retrieved (int): Number of chunks retrieved.
            error (str, optional): Error message if failed.
        """
        entry = self._create_log_entry(
            level="INFO" if status == "completed" else "ERROR",
            message=f"Workflow execution {status}",
            component="workflow_orchestrator",
            workflow_type=workflow_type,
            status=status,
            duration_seconds=duration_seconds,
            tokens_total=tokens_total,
            chunks_retrieved=chunks_retrieved,
            error=error
        )
        self.logger.info(LOGGER_NAME, json.dumps(entry))

"""
Workflow orchestration using state machine pattern for multi-step RAG operations.

Implements stateful workflows like retrieve-summarize-extract for complex document processing.
"""

from typing import Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum
import time

from app.app import App
from config.constants import Constants
from ref.common.exceptions import CoreException

LOGGER_NAME = "#workflow_orchestrator"


class WorkflowType(Enum):
    """Supported workflow types."""
    RETRIEVE_ONLY = "retrieve_only"
    RETRIEVE_AND_SUMMARIZE = "retrieve_and_summarize"
    RETRIEVE_SUMMARIZE_EXTRACT = "retrieve_summarize_extract"
    QUERY_WITH_FOLLOWUP = "query_with_followup"


@dataclass
class WorkflowState:
    """State object for workflow execution."""
    workflow_id: str
    workflow_type: WorkflowType
    status: str = "initialized"
    query: str = ""
    retrieved_chunks: List[str] = field(default_factory=list)
    summary: str = ""
    key_points: List[str] = field(default_factory=list)
    answer: str = ""
    error: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    start_time: float = field(default_factory=time.time)
    end_time: float = 0.0
    tokens_used: Dict[str, int] = field(default_factory=lambda: {
        "embedding": 0,
        "retrieval": 0,
        "summarization": 0,
        "total": 0
    })


class WorkflowOrchestrator:
    """
    Orchestrates multi-step workflows using state machine pattern.
    
    Supports chaining operations: retrieve → summarize → extract → return answer.
    """

    def __init__(self, knowledge_base, summarizer):
        """
        Initialize workflow orchestrator.

        Args:
            knowledge_base: KnowledgeBase instance for query operations.
            summarizer: Summarizer instance for summarization operations.
        """
        self.kb = knowledge_base
        self.summarizer = summarizer

    def execute_workflow(
        self,
        workflow_type: WorkflowType,
        query: str,
        container: str,
        category: str = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Execute a workflow based on type.

        Args:
            workflow_type (WorkflowType): Type of workflow to execute.
            query (str): User query.
            container (str): Blob container for vectors.
            category (str, optional): Category filter.
            **kwargs: Additional parameters for specific workflows.

        Returns:
            dict: Workflow result with answer, summary, key points, token usage.
        """
        workflow_id = f"wf_{int(time.time() * 1000)}"
        state = WorkflowState(
            workflow_id=workflow_id,
            workflow_type=workflow_type,
            query=query
        )

        try:
            state.status = "running"
            App.logger.info(LOGGER_NAME, f"Starting workflow {workflow_id}: {workflow_type.value}")

            if workflow_type == WorkflowType.RETRIEVE_ONLY:
                self._step_retrieve_only(state, query, container, category)
            
            elif workflow_type == WorkflowType.RETRIEVE_AND_SUMMARIZE:
                self._step_retrieve(state, query, container, category)
                self._step_summarize(state, **kwargs)
            
            elif workflow_type == WorkflowType.RETRIEVE_SUMMARIZE_EXTRACT:
                self._step_retrieve(state, query, container, category)
                self._step_summarize(state, **kwargs)
                self._step_extract_key_points(state, **kwargs)
            
            elif workflow_type == WorkflowType.QUERY_WITH_FOLLOWUP:
                self._step_retrieve(state, query, container, category)
                self._step_generate_answer(state)
                # Optional followup summarization
                if kwargs.get('add_summary', False):
                    self._step_summarize(state, **kwargs)

            state.status = "completed"
            state.end_time = time.time()

            return self._format_result(state)

        except Exception as e:
            state.status = "failed"
            state.error = str(e)
            state.end_time = time.time()
            App.logger.error(LOGGER_NAME, f"Workflow {workflow_id} failed: {e}")
            raise CoreException(e) from e

    # ============ Workflow Steps ============

    def _step_retrieve(
        self,
        state: WorkflowState,
        query: str,
        container: str,
        category: str = None
    ) -> None:
        """Retrieve chunks from knowledge base."""
        try:
            App.logger.debug(LOGGER_NAME, f"Step 1: Retrieving chunks for query: {query}")
            
            # Use knowledge base's retrieve_top_k equivalent
            topk_result = self.kb._KnowledgeBase__retrieve_top_k(
                query=query,
                k=Constants.Vector.TOP_K,
                container=container,
                blob_storage_param=self.kb.blob_storage,
                category=category
            )

            if not topk_result.empty:
                state.retrieved_chunks = topk_result['chunk'].tolist()
                state.tokens_used["retrieval"] = len(state.retrieved_chunks) * 10  # Estimate

            App.logger.info(
                LOGGER_NAME,
                f"Retrieved {len(state.retrieved_chunks)} chunks"
            )
        except Exception as e:
            raise CoreException(f"Retrieval step failed: {e}") from e

    def _step_retrieve_only(
        self,
        state: WorkflowState,
        query: str,
        container: str,
        category: str = None
    ) -> None:
        """Retrieve and build answer directly."""
        self._step_retrieve(state, query, container, category)
        self._step_generate_answer(state)

    def _step_summarize(
        self,
        state: WorkflowState,
        summary_length: str = "medium",
        style: str = "bullet_points",
        **kwargs
    ) -> None:
        """Summarize retrieved chunks."""
        try:
            if not state.retrieved_chunks:
                App.logger.warning(LOGGER_NAME, "No chunks to summarize")
                return

            App.logger.debug(LOGGER_NAME, "Step 2: Summarizing chunks")
            
            result = self.summarizer.summarize_chunks(
                state.retrieved_chunks,
                summary_length=summary_length
            )

            state.summary = result["summary"]
            state.tokens_used["summarization"] += result.get("output_tokens", 0)

            App.logger.info(
                LOGGER_NAME,
                f"Summary generated: {len(state.summary)} chars"
            )
        except Exception as e:
            raise CoreException(f"Summarization step failed: {e}") from e

    def _step_extract_key_points(
        self,
        state: WorkflowState,
        max_points: int = 5,
        **kwargs
    ) -> None:
        """Extract key points from summary or chunks."""
        try:
            if not state.summary and not state.retrieved_chunks:
                App.logger.warning(LOGGER_NAME, "No content for key point extraction")
                return

            App.logger.debug(LOGGER_NAME, "Step 3: Extracting key points")
            
            # Extract from summary if available, else from chunks
            text = state.summary if state.summary else "\n\n".join(state.retrieved_chunks[:3])
            
            result = self.summarizer.extract_key_points(text, max_points=max_points)
            state.key_points = result["key_points"]
            state.tokens_used["summarization"] += result.get("output_tokens", 0)

            App.logger.info(LOGGER_NAME, f"Extracted {len(state.key_points)} key points")
        except Exception as e:
            raise CoreException(f"Key point extraction failed: {e}") from e

    def _step_generate_answer(self, state: WorkflowState) -> None:
        """Generate final answer from retrieved chunks."""
        try:
            App.logger.debug(LOGGER_NAME, "Generating final answer")
            
            # Use knowledge base's answer generation
            response = self.kb._KnowledgeBase__get_response(
                query=state.query,
                chat_history=None,
                container=None,
                blob_storage_param=self.kb.blob_storage,
                category=None
            )

            state.answer = response.get("answer", "")
            state.tokens_used["total"] = (
                response.get("input_tokens", 0) +
                response.get("output_tokens", 0) +
                response.get("embedding_tokens", 0)
            )

            App.logger.info(LOGGER_NAME, "Answer generation complete")
        except Exception as e:
            raise CoreException(f"Answer generation failed: {e}") from e

    # ============ Result Formatting ============

    def _format_result(self, state: WorkflowState) -> Dict[str, Any]:
        """Format workflow result for return."""
        duration = (state.end_time - state.start_time) if state.end_time else 0

        return {
            "workflow_id": state.workflow_id,
            "workflow_type": state.workflow_type.value,
            "status": state.status,
            "query": state.query,
            "answer": state.answer,
            "summary": state.summary,
            "key_points": state.key_points,
            "retrieved_chunks_count": len(state.retrieved_chunks),
            "tokens_used": state.tokens_used,
            "duration_seconds": round(duration, 2),
            "error": state.error
        }

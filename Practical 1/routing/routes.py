from fastapi import Body, Header
from fastapi.responses import JSONResponse

from app.app import App
from config.constants import Constants
from utils.helper.client import Client
from utils.helper.summarizer import Summarizer
from utils.helper.workflow_orchestrator import WorkflowOrchestrator, WorkflowType
from utils.helper.structured_logger import StructuredLogger

LOGGER_NAME = "#summarization"

summarizer = Summarizer(App.ragging.cache_service if hasattr(App.ragging, 'cache_service') else None)
structured_logger = StructuredLogger()

# ============ SUMMARIZATION ENDPOINTS ============

@fastAPI.post("/summarize")
def summarize_from_query(
    query: str = Body(..., example="What is remote work policy?"),
    container_name: str = Body(..., example="knowledge-base"),
    summary_length: str = Body("medium", example="short|medium|long"),
    style: str = Body("bullet_points", example="bullet_points|paragraph|numbered"),
    category: str = Body(None, example="HR"),
    client_id: str = Header(..., alias="Client-Id"),
    subscription_id: str = Header(..., alias="Subscription-Id"),
    api_key: str = Header(..., alias="Api-Key"),
    blob_connection_string: str = Header(..., alias="Blob-Connection-String")
):
    """
    Retrieve documents, summarize them, and return summary + key points.
    
    Flow: Query → Retrieve top-k → Summarize → Extract key points → Return
    """
    App.logger.info(LOGGER_NAME, f"Summarize request: query={query}, category={category}")
    
    try:
        # Validate client
        client = Client(
            client_id=client_id,
            subscription_id=subscription_id,
            api_key=api_key
        )
        valid, validation_message = client.is_valid()
        
        if not valid:
            App.logger.warning(LOGGER_NAME, f"Client validation failed: {validation_message}")
            return JSONResponse(
                content={
                    "error": f"Authentication failed: {validation_message}",
                    "status": Constants.Status.FAILED
                },
                status_code=Constants.HTTPStatus.FORBIDDEN
            )
        
        # Initialize KnowledgeBase
        kb = KnowledgeBase(blob_connection_string, client_id, subscription_id)
        
        # Retrieve chunks
        topk = kb._KnowledgeBase__retrieve_top_k(
            query=query,
            container=container_name,
            blob_storage_param=kb.blob_storage,
            category=category
        )
        
        if topk.empty:
            return JSONResponse(
                content={
                    "error": "No relevant documents found",
                    "status": Constants.Status.FAILED
                },
                status_code=Constants.HTTPStatus.NOT_FOUND
            )
        
        chunks = topk['chunk'].tolist()
        
        # Summarize
        summary_result = summarizer.summarize_chunks(chunks, summary_length)
        key_points_result = summarizer.extract_key_points(
            summary_result["summary"],
            max_points=5
        )
        
        # Log operation
        structured_logger.log_summarization_operation(
            query=query,
            status="success",
            chunks_retrieved=len(chunks),
            summary_length=len(summary_result["summary"]),
            key_points_count=len(key_points_result["key_points"]),
            input_tokens=summary_result["input_tokens"],
            output_tokens=summary_result["output_tokens"],
            category=category
        )
        
        return JSONResponse(
            content={
                "summary": summary_result["summary"],
                "key_points": key_points_result["key_points"],
                "chunks_used": len(chunks),
                "tokens_used": {
                    "summary_input": summary_result["input_tokens"],
                    "summary_output": summary_result["output_tokens"],
                    "total": summary_result["input_tokens"] + summary_result["output_tokens"]
                },
                "status": Constants.Status.SUCCESS
            },
            status_code=Constants.HTTPStatus.OK
        )
    
    except Exception as e:
        App.logger.error(LOGGER_NAME, f"Summarization failed: {e}")
        return JSONResponse(
            content={
                "error": str(e),
                "status": Constants.Status.FAILED
            },
            status_code=Constants.HTTPStatus.INTERNAL_SERVER_ERROR
        )

@fastAPI.post("/workflow")
def execute_workflow(
    workflow_type: str = Body(..., example="retrieve_and_summarize"),
    query: str = Body(..., example="What is the company policy?"),
    container_name: str = Body(..., example="knowledge-base"),
    category: str = Body(None, example="HR"),
    client_id: str = Header(..., alias="Client-Id"),
    subscription_id: str = Header(..., alias="Subscription-Id"),
    api_key: str = Header(..., alias="Api-Key"),
    blob_connection_string: str = Header(..., alias="Blob-Connection-String")
):
    """
    Execute a multi-step workflow (retrieve, summarize, extract, answer).
    
    Supported workflows:
    - retrieve_only: Just retrieve and answer
    - retrieve_and_summarize: Retrieve, summarize, answer
    - retrieve_summarize_extract: Retrieve, summarize, extract key points, answer
    """
    App.logger.info(LOGGER_NAME, f"Workflow request: type={workflow_type}, query={query}")
    
    try:
        # Validate client
        client = Client(client_id, subscription_id, api_key)
        valid, validation_message = client.is_valid()
        
        if not valid:
            return JSONResponse(
                content={"error": validation_message, "status": Constants.Status.FAILED},
                status_code=Constants.HTTPStatus.FORBIDDEN
            )
        
        # Initialize components
        kb = KnowledgeBase(blob_connection_string, client_id, subscription_id)
        orchestrator = WorkflowOrchestrator(kb, summarizer)
        
        # Map workflow type
        wf_type_map = {
            "retrieve_only": WorkflowType.RETRIEVE_ONLY,
            "retrieve_and_summarize": WorkflowType.RETRIEVE_AND_SUMMARIZE,
            "retrieve_summarize_extract": WorkflowType.RETRIEVE_SUMMARIZE_EXTRACT,
        }
        
        wf_type = wf_type_map.get(workflow_type)
        if not wf_type:
            return JSONResponse(
                content={"error": f"Unknown workflow type: {workflow_type}"},
                status_code=Constants.HTTPStatus.BAD_REQUEST
            )
        
        # Execute workflow
        result = orchestrator.execute_workflow(
            workflow_type=wf_type,
            query=query,
            container=container_name,
            category=category
        )
        
        # Log workflow execution
        structured_logger.log_workflow_execution(
            workflow_type=workflow_type,
            status=result["status"],
            duration_seconds=result["duration_seconds"],
            tokens_total=result["tokens_used"].get("total", 0),
            chunks_retrieved=result["retrieved_chunks_count"]
        )
        
        return JSONResponse(
            content={**result, "status": Constants.Status.SUCCESS},
            status_code=Constants.HTTPStatus.OK
        )
    
    except Exception as e:
        App.logger.error(LOGGER_NAME, f"Workflow execution failed: {e}")
        return JSONResponse(
            content={"error": str(e), "status": Constants.Status.FAILED},
            status_code=Constants.HTTPStatus.INTERNAL_SERVER_ERROR
        )
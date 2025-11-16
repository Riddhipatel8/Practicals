"""Knowledgebase helpers for building and querying vector stores.

This module implements helpers to build and manage knowledgebases used for
retrieval-augmented generation (RAG). Functions should document Args, Returns,
and Raises in Google style.

Raises:
    RuntimeError: For errors during knowledgebase construction or IO.
"""

import os
from datetime import datetime
import numpy as np
import pandas as pd
import tiktoken
import time
from azure.storage.blob import BlobServiceClient # pylint: disable=no-name-in-module
from ref.common.exceptions import CoreException, DataException
from ref.common.azure_services import blob_storage
from app.app import App
from config.constants import Constants
from utils.data.knowledgebase_data import KnowledgebaseData
from utils.helper.vector import Vector
from utils.helper.cache import CacheService
from utils.helper.langsmith_tracer import LangSmithTracer
from utils.helper.structured_logger import StructuredLogger

LOGGER_NAME = "#knowledgebase"
langsmith_tracer = LangSmithTracer()
structured_logger = StructuredLogger()


class KnowledgeBase:
    def __init__(
        self,
        blob_connection_string,
        client_id,
        subscription_id,
    ):
        """
        Initialize the KnowledgeBase instance.

        This sets up the application instance, logger, database manager, and blob
        storage client.

        Args:
            blob_connection_string (str): Connection string for blob storage.
            client_id (str): Identifier of the client using the knowledgebase.
            subscription_id (str): Subscription identifier associated with the client.

        Returns:
            None

        Raises:
            Exception: Propagates any exception raised while creating App, the
                blob client, or other dependent services.
        """
        App.logger.info(LOGGER_NAME, "KnowledgeBase initialized.")
        self.knowledgebase_data = KnowledgebaseData()  
        blob_client = BlobServiceClient.from_connection_string(blob_connection_string)
        self.blob_storage = blob_storage.BlobStorage(blob_service_client=blob_client)
        self.client_id = client_id
        self.subscription_id = subscription_id
        self.vector = Vector(self.blob_storage, self.client_id)
        self.cache_service = CacheService()

    def __create(
        self,
        file_name: str,
        file_path: str,
        container: str,
        image_container="images",
        vector_container="vector_database",
        category: str = None,
    ):
        """
        Create vectors for a new file and record processing metadata.
        
        With tracing and structured logging.
        """
        App.logger.info(LOGGER_NAME, f"Creating new file entry for file_name={file_name}, category={category}")
        source_file = None
        local_file_path = None
        start_time = time.time()

        try:
            # Generate source_file_id using blob_id format (container/blob_name)
            source_file_id = f"{container}/{file_name}"
            
            # Prepare the local directory path for saving the file (replace '/' with '_' for valid dir names)
            source_file = os.path.join(
                Constants.FileSystem.CHECKPOINT_DIR_NAME,
                self.client_id,
                source_file_id.replace('/', '_'),  # Replace '/' with '_' for valid directory name
                Constants.FileSystem.SOURCE_FILE_DIR_NAME,
            )
            os.makedirs(source_file, exist_ok=True)

            # Download blob from container
            blob_name = file_name
            App.logger.info(LOGGER_NAME, f"Attempting to download blob {blob_name} from container {container}")
            self.blob_storage.download_blob(source_file, container, blob_name)

            # Construct the full local file path for vector processing
            local_file_path = os.path.join(source_file, file_name)

            if not os.path.exists(local_file_path):
                raise Exception(f"Blob download failed or file not found at {local_file_path}")

            # Generate vectors and process the file using the Vector class
            self.vector.create_vector_chain(
                file_id=source_file_id.replace('/', '_'),  # Replace '/' for use in file paths
                file_path=local_file_path,
                images_container=image_container,
                vectors_container=vector_container,
                category=category,
            )
            
            # Log success with structured logging
            duration_ms = (time.time() - start_time) * 1000
            structured_logger.log_file_operation(
                operation="create",
                file_id=source_file_id.replace('/', '_'),
                file_name=file_name,
                blob_id=source_file_id,
                category=category,
                status="success",
                duration_ms=duration_ms
            )
            
            App.logger.info(LOGGER_NAME, f"File creation completed successfully for file_id: {source_file_id}")

        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            structured_logger.log_file_operation(
                operation="create",
                file_id=source_file_id.replace('/', '_') if 'source_file_id' in locals() else "unknown",
                file_name=file_name,
                category=category,
                status="failed",
                error=str(e),
                duration_ms=duration_ms
            )
            App.logger.error(LOGGER_NAME, f"Exception in create for file_name={file_name}: {e}")
            raise CoreException(e) from e

    def __update(
        self,
        file_name: str, 
        container: str,
        image_container="images",
        vector_container="vector_database",
        category: str = None,
    ):
        """
        Update vectors and file metadata for an existing file.
        
        With tracing and structured logging.
        """
        App.logger.info(LOGGER_NAME, f"Updating file entry for file_name={file_name}, category={category}")
        start_time = time.time()
        source_file = None
        local_file_path = None

        try:
            # Generate source_file_id using blob_id format (container/blob_name)
            source_file_id = f"{container}/{file_name}"
            
            source_file = os.path.join(
                Constants.FileSystem.CHECKPOINT_DIR_NAME,
                self.client_id,
                source_file_id.replace('/', '_'),  # Replace '/' with '_' for valid directory name
                Constants.FileSystem.SOURCE_FILE_DIR_NAME,
            )
            os.makedirs(source_file, exist_ok=True)

            blob_name = file_name
            App.logger.info(LOGGER_NAME, f"Attempting to download blob {blob_name} from container {container}")
            self.blob_storage.download_blob(source_file, container, blob_name)
            
            local_file_path = os.path.join(source_file, blob_name)

            if not os.path.exists(local_file_path):
                raise Exception(f"Blob download failed or file not found at {local_file_path}")

            # Delete existing blobs
            blobs_to_delete = []
            image_blobs = self.blob_storage.list_blobs(image_container)
            for blob in image_blobs:
                blob_name_iter = blob["name"]
                if blob_name_iter.startswith(f"{source_file_id}/") or blob_name_iter == source_file_id:
                    blobs_to_delete.append(("image", blob_name_iter))

            vector_blobs = self.blob_storage.list_blobs(vector_container)
            for blob in vector_blobs:
                blob_name_iter = blob["name"]
                if blob_name_iter.startswith(f"{source_file_id}/") or blob_name_iter == source_file_id:
                    blobs_to_delete.append(("vector", blob_name_iter))

            for blob_type, blob_name_to_del in blobs_to_delete:
                container_to_delete = image_container if blob_type == "image" else vector_container
                try:
                    self.blob_storage.delete_blob(container_to_delete, blob_name_to_del)
                    App.logger.debug(LOGGER_NAME, f"Deleted {blob_type} blob: {blob_name_to_del}")
                except Exception as del_err:
                    App.logger.warning(LOGGER_NAME, f"Failed to delete {blob_type} blob {blob_name_to_del}: {del_err}")

            # Update vector
            self.vector.create_vector_chain(
                file_id=source_file_id.replace('/', '_'),  # Replace '/' for use in file paths
                file_path=local_file_path,
                images_container=image_container,
                vectors_container=vector_container,
                category=category,
            )
            
            # Log success
            duration_ms = (time.time() - start_time) * 1000
            structured_logger.log_file_operation(
                operation="update",
                file_id=source_file_id.replace('/', '_'),
                file_name=file_name,
                blob_id=source_file_id,
                category=category,
                status="success",
                duration_ms=duration_ms
            )
            
            App.logger.info(LOGGER_NAME, f"File update completed successfully for file_id: {source_file_id}")

        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            source_file_id = f"{container}/{file_name}" if 'container' in locals() else "unknown"
            structured_logger.log_file_operation(
                operation="update",
                file_id=source_file_id.replace('/', '_'),
                file_name=file_name,
                category=category,
                status="failed",
                error=str(e),
                duration_ms=duration_ms
            )
            App.logger.error(LOGGER_NAME, f"Exception while updating file {file_name}: {e}")
            raise CoreException(e) from e

    def delete(
        self,
        file_name,
        container,
        image_container="images",
        vector_container="vector_database",
        category=None,
    ):
        """
        Delete a file's blobs and soft-delete the file record in the database.
        
        With tracing and structured logging.
        """
        App.logger.info(LOGGER_NAME, f"Deleting file_name={file_name}, category={category}")
        start_time = time.time()
        remarks = None

        try:
            # Get file_id from database
            source_file_id = f"{container}/{file_name}"
            if not source_file_id:
                App.logger.info(LOGGER_NAME, f"File not found in database: {file_name}")
                structured_logger.log_file_operation(
                    operation="delete",
                    file_id="unknown",
                    file_name=file_name,
                    category=category,
                    status="failed",
                    error="File not found in database",
                    duration_ms=(time.time() - start_time) * 1000
                )
                return {"status": Constants.Status.FILE_NOT_FOUND,
                        "message": f"File '{file_name}' not found in database"}

            # Delete blobs
            blobs_found = False
            image_blobs = self.blob_storage.list_blobs(image_container)
            for blob in image_blobs:
                blob_name = blob["name"]
                if blob_name.startswith(f"{source_file_id}/") or blob_name == source_file_id:
                    blobs_found = True
                    del_res = self.blob_storage.delete_blob(image_container, blob_name)
                    if del_res:
                        App.logger.debug(LOGGER_NAME, f"Deleted image blob: {blob_name}")
                    else:
                        App.logger.error(LOGGER_NAME, f"Failed to delete image blob {blob_name}")

            vector_blobs = self.blob_storage.list_blobs(vector_container)
            for blob in vector_blobs:
                blob_name = blob["name"]
                if blob_name.startswith(f"{source_file_id}/") or blob_name == source_file_id:
                    blobs_found = True
                    del_res = self.blob_storage.delete_blob(vector_container, blob_name)
                    if del_res:
                        App.logger.debug(LOGGER_NAME, f"Deleted vector blob: {blob_name}")
                    else:
                        App.logger.error(LOGGER_NAME, f"Failed to delete vector blob {blob_name}")

            if not blobs_found:
                App.logger.warning(LOGGER_NAME, f"No blobs found for file_id: {source_file_id} in either image or vector containers")

            # Re-merge
            base_dir = os.path.join(Constants.FileSystem.CHECKPOINT_DIR_NAME, self.client_id)
            vector_dir = os.path.join(base_dir, Constants.FileSystem.VECTOR_DIR_NAME)
            merged_dir = os.path.join(base_dir, Constants.FileSystem.MERGED_INDEX_DIR_NAME)

            App.logger.info(LOGGER_NAME, "Downloading remaining vector blobs for remerging...")
            self.vector.download_relevant_shards(self.blob_storage, vector_container, vector_dir)

            App.logger.info(LOGGER_NAME, "Remerging all remaining shards...")
            self.vector.merge_and_upload_merged_files(self.blob_storage, vector_container, vector_dir, merged_dir)

            # Log success
            duration_ms = (time.time() - start_time) * 1000
            structured_logger.log_file_operation(
                operation="delete",
                file_id=source_file_id,
                file_name=file_name,
                category=category,
                status="success",
                duration_ms=duration_ms
            )
            
            App.logger.info(LOGGER_NAME, f"File deleted and vectors remerged successfully for file_name: {file_name}")
            remarks = f"File deleted successfully from category: {category}" if category else "File deleted successfully"
            return {"status": Constants.Status.SUCCESS, "message": remarks}

        except DataException as de:
            duration_ms = (time.time() - start_time) * 1000
            structured_logger.log_error(
                component="delete",
                error_message=str(de),
                error_type="DataException",
                context={"file_name": file_name, "category": category}
            )
            raise CoreException(de) from de
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            structured_logger.log_error(
                component="delete",
                error_message=str(e),
                error_type=type(e).__name__,
                context={"file_name": file_name, "category": category}
            )
            App.logger.error(LOGGER_NAME, f"Exception while deleting file: {e}")
            raise CoreException(e) from e

    def ask(
        self,
        question,
        chat_history=None,
        container=None,
        category=None,
    ):
        """
        Process a question and return an answer using the LLM model.
        
        With tracing and structured logging.
        """
        App.logger.info(LOGGER_NAME, f"Ask called with question: {question}, category: {category}")
        start_time = time.time()

        result = {
            Constants.Status.SUCCESS: False,
            "answer": "",
            "input_tokens": 0,
            "output_tokens": 0,
            "embedding_tokens": 0,
            "source_files": [],
            "error_status_code": None,
            "error_message": None,
            "remarks": None,
        }

        try:
            response = self.__get_response(
                query=question,
                chat_history=chat_history,
                container=container,
                blob_storage_param=self.blob_storage,
                category=category,
            )
            result["answer"] = response.get("answer")
            result["input_tokens"] = response.get("input_tokens")
            result["output_tokens"] = response.get("output_tokens")
            result["embedding_tokens"] = response.get("embedding_tokens")

            if response[Constants.Status.SUCCESS]:
                result["remarks"] = "Question answered successfully"
                result[Constants.Status.SUCCESS] = True
            else:
                result["remarks"] = "No context found for the question"
                result["error_message"] = response.get(Constants.Status.ERROR)
                result["error_status_code"] = response.get("error_status_code")

            # Log structured query event
            duration_ms = (time.time() - start_time) * 1000
            structured_logger.log_query_operation(
                query=question,
                status="success" if result[Constants.Status.SUCCESS] else "failed",
                answer_length=len(result["answer"]) if result["answer"] else 0,
                input_tokens=result["input_tokens"],
                output_tokens=result["output_tokens"],
                embedding_tokens=result["embedding_tokens"],
                category=category,
                error=result.get("error_message"),
                duration_ms=duration_ms
            )
            
            return result
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            structured_logger.log_error(
                component="ask",
                error_message=str(e),
                error_type=type(e).__name__,
                context={"question": question[:100], "category": category}
            )
            raise CoreException(e) from e

    def __get_embedding(
        self,
        text: str,
    ) -> np.ndarray:
        """
        Generates an embedding vector for the given text using Azure's
        embedding client.

        Args:
            text (str): The input text to generate the embedding for.

        Returns:
            np.ndarray: The embedding vector as a NumPy array.

        Raises:
            CoreException: If there is an error during embedding generation.
        """
        App.logger.debug(LOGGER_NAME, f"Getting embedding for text: {text[:50]}...")
        client = self.cache_service.get_azure_client("embedding")
        try:
            vector = client.embed_query(text)
            App.logger.debug(LOGGER_NAME, "Embedding retrieved successfully.")
            return np.array(vector, dtype=np.float32)
        except Exception as e:
            App.logger.error(LOGGER_NAME, f"Error getting embedding: {e}")
            raise CoreException(e) from e

    def __retrieve_top_k(
        self,
        query: str,
        k: int = Constants.Vector.TOP_K,
        container: str = None,
        blob_storage_param=None,
        include_scores: bool = False,
        category: str = None,  # Changed from department to category
    ) -> pd.DataFrame:
        """
        Retrieves the top-k most similar results for the given query.

        Args:
            query (str): The input query text.
            k (int, optional): The number of top results to retrieve. Defaults to
                               Constants.Vector.TOP_K.
            container (str, optional): The container name for the index and
                                       metadata.
            blob_storage_param (optional): The blob storage instance.
            include_scores (bool, optional): Whether to include similarity
                                             scores in the results.
            category (str, optional): Filter results by category.

        Returns:
            pd.DataFrame: A DataFrame containing the top-k results.

        Raises:
            CoreException: If there is an error during embedding generation or search.
        """
        App.logger.info(LOGGER_NAME, f"Retrieving top {k} results for query: {query}, category: {category}")
        try:
            emb = self.__get_embedding(query)
            return self.__search_index(
                emb,
                k=k,
                container=container,
                blob_storage_param=blob_storage_param,
                include_scores=include_scores,
                category=category,  # Changed from department to category
            )
        except Exception as e:
            raise CoreException(e) from e

    def __search_index(
        self,
        emb: np.ndarray,
        k: int,
        container: str = None,
        blob_storage_param=None,
        include_scores: bool = False,
        category: str = None,  # Changed from department to category
    ) -> pd.DataFrame:
        """
        Searches the FAISS index for the top-k nearest neighbors to the given
        embedding.

        Args:
            emb (np.ndarray): The embedding vector to search for.
            k (int): The number of top results to retrieve.
            container (str, optional): The container name for the index and
                                       metadata.
            blob_storage_param (optional): The blob storage instance.
            include_scores (bool, optional): Whether to include similarity
                                             scores in the results.
            category (str, optional): Filter results by category.

        Returns:
            pd.DataFrame: A DataFrame containing the search results with
                          vector_id, file_path, chunk, category, and optional score.

        Raises:
            CoreException: If index loading or search operations fail.
        """
        try:
            index, metadata = self.cache_service.load_merged_index_and_metadata(
                container, blob_storage_param, self.client_id
            )
            
            # Filter metadata by category if specified
            if category:
                metadata = metadata[metadata.get("category") == category]
                if metadata.empty:
                    return pd.DataFrame()  # No results for this category
            
            distances, ids = index.search(emb.reshape(1, -1), k * 2 if category else k)  # Get more if filtering
            distances = np.asarray(distances).reshape(-1)
            ids = np.asarray(ids).reshape(-1)

            results = []
            for idx_pos, vid in enumerate(ids):
                if int(vid) == -1:
                    continue
                row = metadata[metadata["vector_id"] == int(vid)]
                if row.empty:
                    continue  # Skip if no metadata or doesn't match category filter
                
                first = row.iloc[0]
                entry = {
                    "vector_id": int(vid),
                    "file_path": first.get("file_path"),
                    "chunk": first.get("chunks", first.get("chunk", "")),
                    "category": first.get("category"),  # Changed from department to category
                }
                print("chunk:", entry["chunk"])
                if include_scores:
                    entry["score"] = float(distances[idx_pos])
                results.append(entry)
                
                # Stop if we have enough results
                if len(results) >= k:
                    break

            return pd.DataFrame(results)
        except Exception as e:
            raise CoreException(e) from e

    def __build_context(
        self,
        topk_df: pd.DataFrame,
    ) -> str:
        """
        Builds a context string from the retrieved top-k results.

        Args:
            topk_df (pd.DataFrame): The DataFrame containing the top-k results.

        Returns:
            str: A string containing the formatted context built from chunks.

        Raises:
            CoreException: If an error occurs while iterating or formatting rows.
        """
        context_str = ""
        try:
            if not topk_df.empty:
                contexts = []
                for _, row in topk_df.iterrows():
                    content = row.get('chunk', row.get('chunks', f"Vector ID: {row.get('vector_id')}"))
                    contexts.append(f"\n{content}")
                context_str = "".join(contexts)
        except Exception as e:
            raise CoreException(e) from e
        # Ensure a consistent string return value when no context is found
        return context_str

    @staticmethod
    def __count_tokens(text_for_embedding: str = "") -> int:
        """
        Counts the number of tokens in the given text.

        Args:
            text_for_embedding (str, optional): The text used for embedding.
                                               Defaults to "".

        Returns:
            int: The number of tokens in the text.

        Raises:
            CoreException: If tokenization fails.
        """
        try:
            enc = tiktoken.get_encoding("cl100k_base")
            embedding_tokens = len(enc.encode(text_for_embedding)) if text_for_embedding else 0
            return embedding_tokens
        except Exception as e:
            raise CoreException(e) from e

    def __prompt_messages(
        self,
        context: str,
        query: str,
        chat_history: list = None,
    ) -> list:
        """
        Prepares the system and user messages for the chat client.

        Args:
            context (str): The context string for the query.
            query (str): The user query.
            chat_history (list, optional): The chat history. Defaults to None.

        Returns:
            list: A list of messages for the chat client in the expected format.

        Raises:
            CoreException: If message construction fails unexpectedly.
        """
        try:
            system_message = (
                "You are a helpful assistant who provides clear, step-by-step "
                "answers using only the information in the provided context.\n\n"
                "### INSTRUCTIONS:\n"
                "- Answer the user's question using **only** the supplied context.\n"
                "- If the context does not contain enough information, respond "
                "politely and naturally, letting the user know you do not "
                "have enough information to answer.\n"
                "- Respond warmly to greetings and offer assistance.\n"
                "- Use natural, conversational language that is friendly and "
                "helpful.\n"
                "- Avoid ending every response with \"If you have any other "
                "questions, please feel free to ask.\" Only use this phrase "
                "when you cannot answer, are greeted, or in other necessary "
                "situations.\n\n"
                "### **Formatting Guidelines:**\n"
                "1. Clearly number each step (1., 2., 3., etc.).\n"
                "2. Display images inline with steps when available: "
                "<img src=\"image link\" class=\"inline-image\" onclick=\"expandImage(this)\">\n"
                "3. Use **bold** for key points and *italic* for emphasis.\n"
                "4. Use bullet points for lists when appropriate.\n"
                "5. Keep answers clear, concise, and well-structured."
            )
            user_message = (
                "You must answer the user's question using ONLY the information "
                "provided in the context below. If the context does not contain "
                "enough information to answer, politely respond that you do not "
                "have enough information. Format your answer using rich text: "
                "use **bold**, *italic*, bullet points, and other formatting as "
                "appropriate for clarity and emphasis.\n\n"
                f"Context:\n{context}\n\nQuestion: {query}\nAnswer:"
            )

            messages = [{"role": "system", "content": system_message}]
            if chat_history:
                messages.extend(chat_history)
            messages.append({"role": "user", "content": user_message})
            return messages

        except Exception as e:
            App.logger.error(LOGGER_NAME, f"Error while preparing prompt messages: {e}")
            raise CoreException(e) from e

    def __get_response(
        self,
        query: str,
        chat_history: list = None,
        container: str = None,
        blob_storage_param=None,
        category: str = None,  # Changed from department to category
    ) -> dict:
        """
        Generates an answer for the given query using the retrieved top-k
        results.

        Args:
            query (str): The user query.
            chat_history (list, optional): The chat history. Defaults to None.
            container (str, optional): The container name for the index and
                                       metadata.
            blob_storage_param (optional): The blob storage instance.
            category (str, optional): Filter results by category.

        Returns:
            dict: A dictionary containing the status, answer, token counts, etc.

        Raises:
            CoreException: For errors during embedding, retrieval, or LLM invocation.
        """
        result = {
            Constants.Status.SUCCESS: False,
            Constants.Status.ERROR: None,
            "answer": "Not found.",
            "input_tokens": 0,
            "output_tokens": 0,
            "embedding_tokens": 0,
            "error_status_code": None,
        }

        try:
            topk = self.__retrieve_top_k(query, container=container,
                                         blob_storage_param=blob_storage_param,
                                         category=category)  # Changed from department to category
            embedding_tokens = self.__count_tokens(text_for_embedding=query)
            print("top_k DataFrame:", topk)
            result["embedding_tokens"] = embedding_tokens

            if topk.empty:
                App.logger.info(LOGGER_NAME, f"No context found for answer generation (category: {category}).")
                result[Constants.Status.ERROR] = "No relevant context found for the query."

            else:
                context = self.__build_context(topk)
                messages = self.__prompt_messages(context, query, chat_history)

                chat_client = self.cache_service.get_azure_client("chat")

                completion = chat_client.chat.completions.create(
                    model=Constants.LLM.AZURE_DEPLOYMENT_NAME,
                    messages=messages,
                )
                answer_text = completion.choices[0].message.content.strip()

                input_tokens = completion.usage.prompt_tokens
                output_tokens = completion.usage.completion_tokens

                App.logger.info(LOGGER_NAME, f"Answer generated. Input tokens: {input_tokens}, "
                                             f"Output tokens: {output_tokens}, "
                                             f"Embedding tokens: {embedding_tokens}")

                result.update({
                    Constants.Status.SUCCESS: True,
                    "answer": answer_text,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                })

        except (DataException, CoreException) as e:
            App.logger.error(LOGGER_NAME, f"Data/Core error generating answer: {str(e)}")
            result[Constants.Status.ERROR] = str(e)
            # If exception provides a status_code attribute, use it; otherwise, default to FORBIDDEN
            result["error_status_code"] = getattr(e, "status_code", Constants.HTTPStatus.FORBIDDEN)
            return result
        except (AttributeError, ValueError, RuntimeError, TypeError) as e:
            App.logger.error(LOGGER_NAME, f"Runtime error generating answer: {str(e)}")
            result[Constants.Status.ERROR] = str(e)
            result["error_status_code"] = Constants.HTTPStatus.INTERNAL_SERVER_ERROR
            return result
        return result

    def handle_blob_event(self, event: dict):
        """
        Handle blob storage events and invoke the appropriate method.

        Args:
            event (dict): The event data from Azure Blob Storage.

        Returns:
            None
        """
        try:
            event_type = event.get('eventType')
            blob_url = event.get('data', {}).get('url', '')
            file_name = event.get('data', {}).get('fileName', '')
            container = event.get('data', {}).get('container', '')
            
            App.logger.info(LOGGER_NAME, f"Processing {event_type} for file: {file_name}")
            
            if event_type == 'Microsoft.Storage.BlobCreated':
                self.__handle_blob_created(file_name, blob_url, container)
            elif event_type == 'Microsoft.Storage.BlobUpdated':
                self.__handle_blob_updated(file_name, blob_url, container)
            elif event_type == 'Microsoft.Storage.BlobDeleted':
                self.__handle_blob_deleted(file_name, container)
            else:
                App.logger.warning(LOGGER_NAME, f"Unknown event type: {event_type}")
                
        except Exception as e:
            App.logger.error(LOGGER_NAME, f"Error handling blob event: {e}")
            raise CoreException(e) from e

    def __handle_blob_created(self, file_name: str, blob_url: str, container: str):
        """
        Handle blob created event.
        
        Args:
            file_name (str): Name of the blob created
            blob_url (str): URL of the blob (from event data)
            container (str): Container name where blob resides
        """
        try:
            App.logger.info(LOGGER_NAME, f"Handling BlobCreated: {file_name} in container: {container}")
            
            # Call __create with extracted parameters
            self.__create(
                file_name=file_name,
                file_path=blob_url,
                container=container,
                image_container="images",
                vector_container="vector_database",
                category='default'
            )
            
            App.logger.info(LOGGER_NAME, f"BlobCreated handled successfully for {file_name}")

        except Exception as e:
            App.logger.error(LOGGER_NAME, f"Error handling BlobCreated for {file_name}: {e}")
            raise CoreException(e) from e

    def __handle_blob_updated(self, file_name: str, blob_url: str, container: str):
        """
        Handle blob updated event.
        
        Args:
            file_name (str): Name of the blob updated
            blob_url (str): URL of the blob (from event data)
            container (str): Container name where blob resides
        """
        try:
            App.logger.info(LOGGER_NAME, f"Handling BlobUpdated: {file_name} in container: {container}")
            
            # Call __update with extracted parameters
            self.__update(
                file_name=file_name,
                container=container,
                image_container="images",
                vector_container="vector_database",
                category='default'
            )
            
            App.logger.info(LOGGER_NAME, f"BlobUpdated handled successfully for {file_name}")

        except Exception as e:
            App.logger.error(LOGGER_NAME, f"Error handling BlobUpdated for {file_name}: {e}")
            raise CoreException(e) from e

    def __handle_blob_deleted(self, file_name: str, container: str):
        """
        Handle blob deleted event.
        
        When a blob is deleted from storage, the blob is already gone.
        Event Grid provides: blob_name, container, URL (invalid), and metadata.
        
        Flow:
        1. Construct blob_id = f"{container}/{file_name}"
        2. Call delete() to remove vector data from database
        3. Delete associated image/vector blobs
        4. Re-merge remaining vectors
        
        Args:
            file_name (str): Name of the deleted blob
            container (str): Container name where blob was stored
        """
        try:
            blob_id = f"{container}/{file_name}"
            App.logger.info(LOGGER_NAME, f"Handling BlobDeleted event for blob_id: {blob_id}")
            App.logger.info(LOGGER_NAME, f"Blob is already deleted from storage. Processing cleanup...")
            
            # Call delete to remove vector data (blob is already gone)
            result = self.delete(
                file_name=file_name,
                container=container,
                image_container="images",
                vector_container="vector_database",
                category='default'
            )
            
            if result.get("status") == Constants.Status.SUCCESS:
                App.logger.info(LOGGER_NAME, f"BlobDeleted handled successfully for blob_id: {blob_id}")
            else:
                App.logger.warning(LOGGER_NAME, f"BlobDeleted cleanup: {result.get('message', 'Unknown error')}")

        except Exception as e:
            App.logger.error(LOGGER_NAME, f"Error handling BlobDeleted for blob_id={container}/{file_name}: {e}")
            raise CoreException(e) from e
"""Vector utilities for embedding manipulation and similarity search helpers.

This module contains helpers for working with embedding vectors, such as
normalization and top-k retrieval helpers. Document functions with Google-style
Args, Returns, and Raises sections.

Raises:
    ValueError: If input vectors are malformed or have mismatched dimensions.
"""


import os
import re
import shutil
import tiktoken
from ref.common.file_operations.file_operations_utils import FileOperationsUtils #pyliner: disable=no-name-in-module
from app.app import App
from config.constants import Constants


LOGGER_NAME = "#vector"
# File extension constants
CSV_EXT = ".csv"
DOCX_EXT = ".docx"
INDEX_EXT = ".index"
NPY_EXT = ".npy"
PDF_EXT = ".pdf"
TXT_EXT = ".txt"
XLS_EXT = ".xls"
XLSX_EXT = ".xlsx"


class Vector:
    """
    Class responsible for generating vector indices from files and handling
    related blob storage uploads/downloads.
    """

    def __init__(self, blob_storage, client_id):
        """
        Initializes the Vector instance with blob storage and client ID.

        Args:
            blob_storage: Blob storage helper instance used for upload/download operations.
            client_id (str): The client identifier used to organize file paths.

        Raises:
            AttributeError: If required attributes are missing on blob_storage.
            TypeError: If client_id is not a string.
        """
        try:
            self.blob_storage = blob_storage
            self.client_id = client_id
        except (AttributeError, TypeError) as e:
            App.logger.error(LOGGER_NAME, f"Error initializing Vector: {e}")
            raise

    # ------------------ Helper Methods ------------------ #
    def save_base64_file(self, file_name, file_content_b64, source_dir):
        """
        Saves base64 encoded content to a temporary file.

        Args:
            file_name (str): Name to save the file as.
            file_content_b64 (str): Base64 encoded file content.
            source_dir (str): Directory where the file will be written.

        Returns:
            dict: Result dictionary containing status, error message (if any),
                and HTTP error code when applicable.

        Raises:
            OSError: If file write fails.
            ValueError: If the base64 content is invalid.
            TypeError: If input types are incorrect.
        """
        result = {Constants.Status.SUCCESS: False, Constants.Status.ERROR: None, "error_status_code": None}
        try:
            result[Constants.Status.SUCCESS] = FileOperationsUtils.base64_to_file(
                file_name, file_content_b64, source_dir
            )
            App.logger.debug(LOGGER_NAME, f"File saved: {result[Constants.Status.SUCCESS]}")
        except (OSError, ValueError, TypeError) as e:
            result[Constants.Status.ERROR] = str(e)
            result["error_status_code"] = Constants.HTTPStatus.INTERNAL_SERVER_ERROR
            App.logger.error(LOGGER_NAME, f"Error saving base64 file: {e}")
        return result

    def __extract_content(self, file_path, images_dir):
        """
        Detects file extension and delegates extraction to the appropriate processor.

        Args:
            file_path (str): Path to the source file to extract.
            images_dir (str): Directory to store extracted images.

        Returns:
            dict: Result dictionary with keys 'ext', 'data', success flag and error.

        Raises:
            OSError: If file system operations fail.
            ValueError: If file type is unsupported or extraction fails.
            TypeError: If returned data is of unexpected type.
        """
        result = {Constants.Status.SUCCESS: False, Constants.Status.ERROR: None, "ext": None, "data": None}
        try:
            result["ext"] = os.path.splitext(file_path)[1]
            os.makedirs(images_dir, exist_ok=True)

            if result["ext"] == PDF_EXT:
                result["data"] = App.pdf_processor.extract_content(file_path, images_dir,None,True)
            elif result["ext"] == DOCX_EXT:
                result["data"] = App.docx_processor.extract_content(file_path, images_dir,None,True)
            elif result["ext"] in [CSV_EXT, XLSX_EXT, XLS_EXT]:
                result["data"] = App.excel_processor.extract_content(file_path, images_dir,True)
            else:
                raise ValueError(f"Unsupported file type: {result['ext']}")

            if not isinstance(result["data"], dict):
                App.logger.warning(
                    LOGGER_NAME,
                    f"Extraction returned unexpected type {type(result['data'])} for {file_path}",
                )
            result[Constants.Status.SUCCESS] = True
        except (OSError, ValueError, TypeError) as e:
            result[Constants.Status.ERROR] = str(e)
            App.logger.error(LOGGER_NAME, f"Error extracting content for {file_path}: {e}")
        return result

    def __upload_images(self, file_id, images_container, blob_storage, data, ext):
        """
        Uploads extracted images to blob storage and maps local UIDs to remote URLs.

        Args:
            file_id (str): Identifier for the file whose images are uploaded.
            images_container (str): Blob container for images.
            blob_storage: Blob storage helper with upload_file method.
            data (dict): Extracted content containing image paths and UIDs.
            ext (str): File extension that controls how images are discovered.

        Returns:
            dict: Result containing success flag, error (if any) and uid->url map.

        Raises:
            OSError: If local image files cannot be read.
            RuntimeError: If upload_file on blob_storage fails.
            ValueError/TypeError: For malformed image metadata.
        """
        result = {Constants.Status.SUCCESS: False, Constants.Status.ERROR: None, "uid_to_url": {}}
        try:
            if ext in [PDF_EXT, DOCX_EXT]:
                image_list = data.get("images", [])
            elif ext in [CSV_EXT, XLSX_EXT, XLS_EXT]:
                image_list = []
                for sheet in data.get("sheets", []):
                    image_list.extend(sheet.get("images", []))
            else:
                image_list = []

            for image_info in image_list:
                local_path = image_info["path"]
                original_name = os.path.basename(local_path)
                blob_name = f"{file_id}/{original_name}"
                url = blob_storage.upload_file(local_path, images_container, blob_name)
                result["uid_to_url"][image_info["uid"]] = url
                App.logger.info(LOGGER_NAME, f"Uploaded image {local_path} -> {url}")
            result[Constants.Status.SUCCESS] = True
        except (OSError, ValueError, TypeError, RuntimeError) as e:
            result[Constants.Status.ERROR] = str(e)
            App.logger.error(LOGGER_NAME, f"Error uploading images: {e}")
        return result

    def __replace_placeholders(self, data, uid_to_url, ext):
        """
        Replaces image placeholders and renders tables in the extracted text.

        Args:
            data (dict): Extracted content structure that may contain placeholders.
            uid_to_url (dict): Mapping from local image UIDs to external URLs.
            ext (str): File extension controlling replacement behavior.

        Returns:
            dict: Result including transformed data, success flag and error.

        Raises:
            ValueError: If data structure is invalid.
            TypeError: If fields are missing or of wrong type.
        """
        result = {Constants.Status.SUCCESS: False, Constants.Status.ERROR: None, "data": data}
        try:
            if ext == PDF_EXT:
                result["data"] = self.__replace_placeholders_pdf(data, uid_to_url)
            elif ext == DOCX_EXT:
                result["data"] = self.__replace_placeholders_docx(data, uid_to_url)
            elif ext in [CSV_EXT, XLSX_EXT, XLS_EXT]:
                result["data"] = self.__replace_placeholders_excel(data, uid_to_url)
            result[Constants.Status.SUCCESS] = True
        except (ValueError, TypeError) as e:
            result[Constants.Status.ERROR] = str(e)
            App.logger.error(LOGGER_NAME, f"Error replacing placeholders: {e}")
        return result

    def __replace_placeholders_pdf(self, data, uid_to_url):
        """
        Replace image placeholders in PDF extracted text with markdown image links.

        Args:
            data (dict): PDF extraction result containing a 'text' mapping of pages.
            uid_to_url (dict): Mapping of image UIDs to URLs.

        Returns:
            dict: Result containing transformed data and status fields.

        Raises:
            TypeError: If data structure is malformed.
            KeyError: If expected keys are missing.
        """
        result = {Constants.Status.SUCCESS: False, Constants.Status.ERROR: None, "data": data}
        try:
            for page, _ in data["text"].items():
                for uid, url in uid_to_url.items():
                    data["text"][page] = data["text"][page].replace(f"![{uid}]", f"![image]({url})")
            result["data"] = data
            result[Constants.Status.SUCCESS] = True
        except (TypeError, KeyError) as e:
            result[Constants.Status.ERROR] = str(e)
            App.logger.error(LOGGER_NAME, f"Error replacing placeholders for PDF: {e}")
        return result

    def __replace_placeholders_docx(self, data, uid_to_url):
        """
        Replace image placeholders and render tables for DOCX extracted data.

        Args:
            data (dict): DOCX extraction result containing 'text' and optional 'tables'.
            uid_to_url (dict): Mapping of image UIDs to URLs.

        Returns:
            dict: Result containing transformed data and status fields.

        Raises:
            TypeError: If data types are unexpected.
            KeyError: If keys referenced in the transformation are missing.
        """
        result = {Constants.Status.SUCCESS: False, Constants.Status.ERROR: None, "data": data}
        try:
            for uid, url in uid_to_url.items():
                data["text"]["content"] = data["text"]["content"].replace(f"![{uid}]", f"![image]({url})")
            if "tables" in data and isinstance(data["tables"], list):
                for table in data["tables"]:
                    table_uid = table.get("uid")
                    table_content = table.get("content")
                    if table_uid and table_content:
                        md_table = ""
                        if table_content:
                            md_table += "| " + " | ".join(table_content[0]) + " |\n"
                            md_table += "| " + " | ".join(["---"] * len(table_content[0])) + " |\n"
                            for row in table_content[1:]:
                                md_table += "| " + " | ".join(row) + " |\n"
                        data["text"]["content"] = data["text"]["content"].replace(
                            f"[TABLE:{table_uid}]", md_table.strip()
                        )
            result["data"] = data
            result[Constants.Status.SUCCESS] = True
        except (TypeError, KeyError) as e:
            result[Constants.Status.ERROR] = str(e)
            App.logger.error(LOGGER_NAME, f"Error replacing placeholders for DOCX: {e}")
        return result

    def __replace_placeholders_excel(self, data, uid_to_url):
        """
        Replace image placeholders in Excel sheet text contents with links.

        Args:
            data (dict): Excel extraction result containing sheet dicts with 'text'.
            uid_to_url (dict): Mapping of image UIDs to URLs.

        Returns:
            dict: Result containing transformed data and status fields.

        Raises:
            TypeError: If sheet data is not iterable or lacks expected keys.
            KeyError: If expected mapping keys are missing.
        """
        result = {Constants.Status.SUCCESS: False, Constants.Status.ERROR: None, "data": data}
        try:
            for sheet in data.get("sheets", []):
                for uid, url in uid_to_url.items():
                    sheet["text"] = sheet["text"].replace(f"![{uid}]", f"![image]({url})")
            result["data"] = data
            result[Constants.Status.SUCCESS] = True
        except (TypeError, KeyError) as e:
            result[Constants.Status.ERROR] = str(e)
            App.logger.error(LOGGER_NAME, f"Error replacing placeholders for Excel: {e}")
        return result

    def __save_combined_text(self, file_id, data, ext, docs_dir):
        """
        Combines extracted text into a single text file and counts tokens for the embedding model.

        Args:
            file_id (str): Identifier for the file being processed.
            data (dict): Extracted data structure containing text content.
            ext (str): File extension that controls combining logic.
            docs_dir (str): Directory where the combined text file will be saved.

        Returns:
            dict: Result containing path to text file, token count, success flag and error.

        Raises:
            OSError: If writing the text file fails.
            TypeError/ValueError: If data is malformed.
        """
        result = {Constants.Status.SUCCESS: False, Constants.Status.ERROR: None, "text_file_path": None, "num_tokens": 0}
        try:
            if ext == PDF_EXT:
                combined_text = ""
                for page, content in data["text"].items():
                    # Remove existing Markdown-style hyperlinks from the content
                    content = re.sub(r'\[https?://[^\]]+\]\(https?://[^\)]+\)', '', content)
                    # Append hyperlinks for this page at the end
                    page_num = int(page.split('_')[1])
                    page_hyperlinks = [h for h in data.get("hyperlinks", []) if h.get("page") == page_num]
                    for h in page_hyperlinks:
                        uri = h.get("uri", "")
                        if uri:
                            content += f'\n[{uri}]({uri})'
                    combined_text += f"--- Page {page} ---\n{content}\n"
            elif ext == DOCX_EXT:
                combined_text = data["text"]["content"]
                # Normalize single newlines to spaces to prevent concatenation issues in chunking
                combined_text = re.sub(r'\n(?!\n)', ' ', combined_text)
            elif ext in [CSV_EXT, XLSX_EXT, XLS_EXT]:
                # Use header-enhanced text from extraction
                structured_sections = []
                
                for sheet in data.get("sheets", []):
                    sheet_text = sheet['text']
                    sheet_name = sheet.get('name', 'unknown_sheet')
                    
                    structured_sections.append(f"=== Sheet: {sheet_name} ===\n{sheet_text}")
                
                # Join sections with clear separators
                combined_text = '\n\n' + ('='*80) + '\n\n'.join(structured_sections)
            else:
                combined_text = ""

            encoding = tiktoken.encoding_for_model(Constants.Vector.EMBEDDING_MODEL)
            tokens = encoding.encode(combined_text)
            result["num_tokens"] = len(tokens)
            App.logger.info(LOGGER_NAME, f"Combined text token count: {result['num_tokens']}")

            result["text_file_path"] = os.path.join(docs_dir, f"{file_id}{TXT_EXT}")
            os.makedirs(os.path.dirname(result["text_file_path"]), exist_ok=True)
            with open(result["text_file_path"], "w", encoding="utf-8") as text_file:
                text_file.write(combined_text)
            
            # Debug print: Show the combined text being saved for ragging
            App.logger.debug(LOGGER_NAME, f"Combined text for ragging: {combined_text}")
            
            App.logger.info(LOGGER_NAME, f"Combined text saved at {result['text_file_path']}")

            result[Constants.Status.SUCCESS] = True
        except (OSError, TypeError, ValueError) as e:
            result[Constants.Status.ERROR] = str(e)
            App.logger.error(LOGGER_NAME, f"Error saving combined text: {e}")
        return result

    def __index_file(self, text_file_path, vector_dir, category=None):
        """
        Indexes a text file into vector shards using the Ragging helper.

        Args:
            text_file_path (str): Local path to the text file to index.
            vector_dir (str): Directory where local vector shards will be stored.
            category (str, optional): Category identifier for filtering.

        Returns:
            dict: Result containing local CSV/index paths, success flag and error.

        Raises:
            OSError: If file system operations fail.
            RuntimeError: If indexing fails inside the Ragging helper.
            ValueError/TypeError: For invalid input values.
        """
        result = {Constants.Status.SUCCESS: False, Constants.Status.ERROR: None, "local_csv": None, "local_index": None}
        try:
            App.logger.info(LOGGER_NAME, "Indexing file...")
            os.makedirs(vector_dir, exist_ok=True)

            # Improved chunking parameters for better semantic preservation

            App.ragging.index_file(
                vector_dir, text_file_path, Constants.Vector.CHUNK_SIZE, Constants.Vector.CHUNK_OVERLAP, category
            )

            base = os.path.basename(text_file_path)
            result["local_index"] = os.path.join(
                Constants.FileSystem.CHECKPOINT_DIR_NAME, self.client_id, Constants.FileSystem.VECTOR_DIR_NAME, base + INDEX_EXT
            )
            result["local_csv"] = os.path.join(
                Constants.FileSystem.CHECKPOINT_DIR_NAME, self.client_id, Constants.FileSystem.VECTOR_DIR_NAME, base + CSV_EXT
            )
            result[Constants.Status.SUCCESS] = True
        except (OSError, RuntimeError, ValueError, TypeError) as e:
            result[Constants.Status.ERROR] = str(e)
            App.logger.error(LOGGER_NAME, f"Error indexing file: {e}")
        return result

    def __upload_vector_shards(self, blob_storage, vectors_container, file_id, local_csv, local_index, vector_dir):
        """
        Uploads local vector shard files to blob storage and cleans up the local directory.

        Args:
            blob_storage: Blob storage helper instance with upload_file method.
            vectors_container (str): Container name for vectors.
            file_id (str): File identifier used for naming blobs.
            local_csv (str): Path to local CSV shard file.
            local_index (str): Path to local index shard file.
            vector_dir (str): Local directory to delete after upload.

        Returns:
            dict: Result indicating success or the encountered error.

        Raises:
            OSError/RuntimeError: If upload or file cleanup fails.
            ValueError/TypeError: For invalid parameters.
        """
        result = {Constants.Status.SUCCESS: False, Constants.Status.ERROR: None}
        try:
            App.logger.info(LOGGER_NAME, "Uploading vector shards...")
            blob_storage.upload_file(local_csv, vectors_container, f"{file_id}/{file_id}_checkpoints.csv")
            blob_storage.upload_file(local_index, vectors_container, f"{file_id}/{file_id}_checkpoints.index")
            result[Constants.Status.SUCCESS] = True
        except (OSError, RuntimeError, ValueError, TypeError) as e:
            result[Constants.Status.ERROR] = str(e)
            App.logger.error(LOGGER_NAME, f"Failed to upload vector shards: {e}")
        finally:
            self.__delete_directory(vector_dir)
        return result

    def download_relevant_shards(self, blob_storage, vectors_container, vector_dir):
        """
        Downloads relevant vector shard blobs (excluding merged Knowledge_based_model files).

        Args:
            blob_storage: Blob storage helper instance with list_blobs and download_blob.
            vectors_container (str): Container name where vector shards reside.
            vector_dir (str): Local directory to download blobs into.

        Returns:
            dict: Result indicating success or error encountered.

        Raises:
            OSError/RuntimeError: If download or file writes fail.
            ValueError/TypeError: For unexpected blob list format.
        """
        result = {Constants.Status.SUCCESS: False, Constants.Status.ERROR: None}
        try:
            App.logger.info(LOGGER_NAME, "Downloading relevant blobs (excluding Knowledge_based_model files)...")
            all_blobs = blob_storage.list_blobs(vectors_container)
            exclude_names = {Constants.FileSystem.CSV_FILE_NAME, Constants.FileSystem.INDEX_FILE_NAME}
            relevant_blobs = [blob["name"] for blob in all_blobs if os.path.basename(blob["name"]) not in exclude_names]
            App.logger.debug(LOGGER_NAME, f"relevant_blobs: {relevant_blobs}")

            os.makedirs(vector_dir, exist_ok=True)

            for blob_name in relevant_blobs:
                blob_storage.download_blob(vector_dir, vectors_container, blob_name)
                App.logger.info(LOGGER_NAME, f"Downloaded: {blob_name} -> {vector_dir}")
            result[Constants.Status.SUCCESS] = True
        except (OSError, RuntimeError, ValueError, TypeError) as e:
            result[Constants.Status.ERROR] = str(e)
            App.logger.error(LOGGER_NAME, f"Failed to download all relevant blobs: {e}")
        return result

    def merge_and_upload_merged_files(self, blob_storage, vectors_container, vector_dir, merged_dir):
        """
        Merges all shard files into consolidated index and CSV, uploads them, and
        optionally cleans up local directories.

        Args:
            blob_storage: Blob storage helper instance with upload_file.
            vectors_container (str): Container name to upload merged artifacts.
            vector_dir (str): Directory containing downloaded shard files.
            merged_dir (str): Directory to write merged index and CSV files.

        Returns:
            dict: Result containing success flag and error message if any.

        Raises:
            OSError/RuntimeError: If merging or upload fails.
            ValueError/TypeError: For invalid input parameters.
        """
        result = {Constants.Status.SUCCESS: False, Constants.Status.ERROR: None}
        try:
            App.logger.info(LOGGER_NAME, "Merging all shards...")

            os.makedirs(merged_dir, exist_ok=True)

            merged_index_file_path = os.path.join(merged_dir, Constants.FileSystem.INDEX_FILE_NAME)
            merged_csv_file_path = os.path.join(merged_dir, Constants.FileSystem.CSV_FILE_NAME)

            App.ragging.merge_all_shards(vector_dir, merged_index_file_path, merged_csv_file_path)

            App.logger.info(LOGGER_NAME, "Uploading merged files")
            blob_storage.upload_file(merged_csv_file_path, vectors_container, Constants.FileSystem.CSV_FILE_NAME)
            blob_storage.upload_file(merged_index_file_path, vectors_container, Constants.FileSystem.INDEX_FILE_NAME)
            result[Constants.Status.SUCCESS] = True
        except (OSError, RuntimeError, ValueError, TypeError) as e:
            result[Constants.Status.ERROR] = str(e)
            App.logger.error(LOGGER_NAME, f"Failed to upload merged files: {e}")
        finally:
            # self.__delete_directory(vector_dir)
            self.__delete_directory(merged_dir)
        return result

    def __delete_directory(self, dir_path):
        """
        Deletes a local directory and ignores errors during removal.

        Args:
            dir_path (str): Path to the directory to delete.

        Returns:
            None

        Raises:
            None: Errors are logged but not propagated.
        """
        try:
            shutil.rmtree(dir_path, ignore_errors=True)
        except (OSError, RuntimeError) as e:
            App.logger.warning(LOGGER_NAME, f"Failed to delete {dir_path}: {e}")

    # ------------------ Main Orchestration ------------------ # 
    def create_vector_chain(self, file_id, file_path, images_container, vectors_container, category=None):
        """
        Orchestrates the full vector creation chain using helper methods.

        This method executes extraction, image upload, placeholder replacement,
        text combination, indexing, shard upload, shard download, and merging.

        Args:
            file_id (str): Identifier for the source file within the client context.
            file_path (str): Local path to the source file to process.
            images_container (str): Blob container to store images.
            vectors_container (str): Blob container to store vector shards and merged artifacts.
            category (str, optional): Category identifier for the file.

        Returns:
            dict: Result dictionary including success flag, token_count, metadata,
                  error and HTTP error code when applicable.

        Raises:
            OSError/RuntimeError/ValueError/TypeError: Various errors may be raised
                during processing; this method captures them and returns an error result.
        """
        result = {
            Constants.Status.SUCCESS: False,
            Constants.Status.ERROR: None,
            "token_count": 0,
            "metadata": None,
            "error_status_code": None,
        }
        App.logger.info(LOGGER_NAME, f"Starting file extraction for category: {category}...")

        base_dir = os.path.join(Constants.FileSystem.CHECKPOINT_DIR_NAME, self.client_id)
        docs_dir = os.path.join(base_dir, file_id, Constants.FileSystem.DOCS_DIR_NAME)
        images_dir = os.path.join(base_dir, file_id, Constants.FileSystem.IMAGE_DIR_NAME)
        source_dir = os.path.join(base_dir, file_id, Constants.FileSystem.SOURCE_FILE_DIR_NAME)
        vector_dir = os.path.join(base_dir, Constants.FileSystem.VECTOR_DIR_NAME)
        merged_dir = os.path.join(base_dir, Constants.FileSystem.MERGED_INDEX_DIR_NAME)

        ext = None
        try:
            # STEP 1: Extract
            extract_result = self.__extract_content(file_path, images_dir)
            if extract_result[Constants.Status.SUCCESS]:
                ext = extract_result["ext"]
                data = extract_result["data"]
                result["metadata"] = data.get("metadata")
                App.logger.info(LOGGER_NAME, f"File extraction complete.{data}")

                # STEP 2: Upload Images
                upload_result = self.__upload_images(file_id, images_container, self.blob_storage, data, ext)
                if upload_result[Constants.Status.SUCCESS]:
                    uid_to_url = upload_result["uid_to_url"]

                    # STEP 3: Replace placeholders
                    replace_result = self.__replace_placeholders(data, uid_to_url, ext)
                    if replace_result[Constants.Status.SUCCESS]:

                        # STEP 4: Save combined text
                        save_result = self.__save_combined_text(file_id, data, ext, docs_dir)
                        if save_result[Constants.Status.SUCCESS]:
                            text_file_path = save_result["text_file_path"]
                            result["token_count"] = save_result["num_tokens"]

                            # STEP 5: Index file with category parameter
                            index_result = self.__index_file(text_file_path, vector_dir, category)
                            if index_result[Constants.Status.SUCCESS]:
                                local_csv = index_result["local_csv"]
                                local_index = index_result["local_index"]

                                # STEP 6: Upload vector shards
                                upload_shard_result = self.__upload_vector_shards(
                                    self.blob_storage, vectors_container, file_id,
                                    local_csv, local_index, vector_dir
                                )
                                if upload_shard_result[Constants.Status.SUCCESS]:

                                    # STEP 7: Download relevant shards
                                    download_result = self.download_relevant_shards(
                                        self.blob_storage, vectors_container, vector_dir
                                    )
                                    if download_result[Constants.Status.SUCCESS]:

                                        # STEP 8: Merge and upload merged artifacts
                                        merge_result = self.merge_and_upload_merged_files(
                                            self.blob_storage, vectors_container, vector_dir, merged_dir
                                        )
                                        if merge_result[Constants.Status.SUCCESS]:
                                            App.logger.info(LOGGER_NAME, f"Vector chain creation complete for category: {category}.")
                                            result[Constants.Status.SUCCESS] = True
                                        else:
                                            result[Constants.Status.ERROR] = merge_result[Constants.Status.ERROR]
                                    else:
                                        result[Constants.Status.ERROR] = download_result[Constants.Status.ERROR]
                                else:
                                    result[Constants.Status.ERROR] = upload_shard_result[Constants.Status.ERROR]
                            else:
                                result[Constants.Status.ERROR] = index_result[Constants.Status.ERROR]
                        else:
                            result[Constants.Status.ERROR] = save_result[Constants.Status.ERROR]
                    else:
                        result[Constants.Status.ERROR] = replace_result[Constants.Status.ERROR]
                else:
                    result[Constants.Status.ERROR] = upload_result[Constants.Status.ERROR]
            else:
                result[Constants.Status.ERROR] = extract_result[Constants.Status.ERROR]

        except (OSError, RuntimeError, ValueError, TypeError) as e:
            result[Constants.Status.ERROR] = str(e)
            result["error_status_code"] = Constants.HTTPStatus.INTERNAL_SERVER_ERROR
            App.logger.error(LOGGER_NAME, f"Unexpected error in createVectorChain: {e}")

        finally:
            self.__delete_directory(docs_dir)
            self.__delete_directory(images_dir)
            self.__delete_directory(source_dir)

        return result
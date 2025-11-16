"""
Module for ragging operations, including text chunking, embedding, and vector indexing.
"""

import hashlib
import os
import faiss
import numpy as np
import pandas as pd
from langchain.text_splitter import RecursiveCharacterTextSplitter

class Ragging:
    """
    Class for handling ragging operations, including text chunking, embedding, and vector indexing.
    """

    def __init__(self, model, dim):
        """
        Initializes the Ragging class with configuration for indexing and embedding.

        Args:
            model: Embedding model to generate vector representations.
            dim (int): Dimension of the embedding vectors.
        """
        self.dim = dim
        self.embedding_model = model
        self.merged_index = None
        self.merged_metadata_df = None

    def chunk_file(self, file_path, chunk_size, chunk_overlap):
        """
        Splits a file into smaller chunks using RecursiveCharacterTextSplitter.

        Args:
            file_path (str): Path to the file to be chunked.
            chunk_size (int): Size of each chunk in characters.
            chunk_overlap (int): Overlap size between chunks.

        Returns:
            List[str]: List of text chunks.

        Raises:
            FileNotFoundError: If the file does not exist.
            RuntimeError: If an error occurs during chunking.
        """
        try:
            # Check the file exists
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"File not found: {file_path}")

            # Open the file and read its contents as text
            with open(file_path, 'r', encoding="utf-8") as f:
                text = f.read()

            # For Excel files, use RecursiveCharacterTextSplitter with \n separator to preserve rows
            if file_path.lower().endswith(('.csv', '.xlsx', '.xls')):
                splitter = RecursiveCharacterTextSplitter(
                    separators=["\n"],  # Preserve row boundaries
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap,
                    length_function=len
                )
                chunks = splitter.split_text(text)
            else:
                # Default for other files
                splitter = RecursiveCharacterTextSplitter(
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap,
                    length_function=len
                )
                chunks = splitter.split_text(text)
            return chunks
        except Exception as e:
            raise RuntimeError(f"Error while chunking file '{file_path}': {e}") from e

    def generate_vector_id(self, file_path, chunk_hash):
        """
        Generates a unique vector ID for a file chunk.

        Args:
            file_path (str): Path to the file.
            chunk_hash (str): Hash of the chunk content.

        Returns:
            int: Unique vector ID.

        Raises:
            RuntimeError: If an error occurs during vector ID generation.
        """
        try:
            # Combine file path, chunk hash, and hash length to create a unique string
            combined = f"{file_path}_{chunk_hash}_{len(chunk_hash)}"
            # Generate an MD5 hash of the combined string, convert to int, and fit into 63 bits
            vid = int(hashlib.md5(combined.encode()).hexdigest(), 16) % (2**63 - 1)
            # Generate and return the unique vector id
            return vid
        except Exception as e:
            raise RuntimeError(f"Error generating vector ID for file '{file_path}' and chunk hash '{chunk_hash}': {e}") from e

    def encode_chunks(self, chunks):
        """
        Encodes text chunks into embedding vectors.

        Args:
            chunks (List[str]): List of text chunks.

        Returns:
            np.ndarray: Array of embedding vectors.

        Raises:
            RuntimeError: If an error occurs during encoding.
        """
        try:
            # Use the embedding model to encode each chunk into a vector
            # embed_documents returns a list of embedding vectors for the input chunks
            embs = np.array(self.embedding_model.embed_documents(chunks))
            # Return the array of embedding vectors
            return embs
        except Exception as e:
            raise RuntimeError(f"Error encoding chunks: {e}") from e

    def save_shard_metadata(self, shard_dir, file_path, ids, chunk_hashes, chunks, category=None):
        """
        Saves the shard metadata for a file.

        Args:
            shard_dir (str): Path to the shard directory.
            file_path (str): Path to the file.
            ids (List[int]): List of vector IDs.
            chunk_hashes (List[str]): List of chunk hashes.
            chunks (List[str]): List of text chunks.
            category (str, optional): Category identifier for filtering.

        Raises:
            RuntimeError: If an error occurs while saving the shard metadata.
        """
        # check if directory present else through error
        if not os.path.exists(shard_dir):
            raise ValueError(f"Shard directory not found: {shard_dir}")
        try:
            # Create a DataFrame to store metadata for each chunk
            df = pd.DataFrame({
            "vector_id": ids,  # Unique vector IDs for each chunk
            "file_path": [file_path] * len(ids),  # The file path for each chunk
            "chunk": chunks,  # The actual text chunk
            "chunk_hash": chunk_hashes,  # Hash of each chunk for uniqueness
            "category": [category] * len(ids) if category else [None] * len(ids)  # Category for filtering
            })

            # Save the metadata DataFrame as a CSV file in the shard directory
            df.to_csv(os.path.join(shard_dir, os.path.basename(file_path) + ".csv"),
                      index=False)
        except Exception as e:
            raise RuntimeError(f"Error saving shard metadata for file '{file_path}': {e}") from e

    def index_file(self, shard_dir, file_path, chunk_size, chunk_overlap, category=None):
        """
        Indexes a file by creating embeddings and saving shard data.

        Args:
            shard_dir (str): Path to the shard directory.
            file_path (str): Path to the file to be indexed.
            chunk_size (int): Size of each chunk in characters.
            chunk_overlap (int): Number of overlapping characters between chunks.
            category (str, optional): Category identifier for filtering.

        Raises:
            FileNotFoundError: If the file does not exist.
            RuntimeError: If an error occurs during indexing.
        """
        # check if directory present else through error
        if not os.path.exists(shard_dir):
            raise ValueError(f"Shard directory not found: {shard_dir}")
        try:
            # Check the file exists
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"File not found: {file_path}")

            # Split the file into text chunks
            chunks = self.chunk_file(file_path, chunk_size, chunk_overlap)

            # Encode the text chunks into embedding vectors
            embeddings = self.encode_chunks(chunks)

            # Generate a hash for each chunk for uniqueness
            chunk_hashes = [hashlib.md5(chunk.encode()).hexdigest() for chunk in chunks]

            # Generate a unique vector ID for each chunk using file path and chunk hash
            ids = [self.generate_vector_id(file_path, h) for h in chunk_hashes]

            # Save the FAISS index and embeddings for this file
            self.save_shard_index(shard_dir, file_path, embeddings, ids)

            # Save the metadata (vector IDs, file path, chunk text, chunk hashes, category) for this file
            self.save_shard_metadata(shard_dir, file_path, ids, chunk_hashes, chunks, category)

        except Exception as e:
            raise RuntimeError(f"Error indexing file '{file_path}': {e}") from e

    def delete_file(self, shard_dir, file_path):
        """
        Deletes all shard files associated with a file.

        Args:
            shard_dir (str): Path to the shard directory.
            file_path (str): Path to the file to be deleted.

        Raises:
            FileNotFoundError: If a shard file does not exist.
            RuntimeError: If an error occurs while deleting shard files.
        """
        # check if directory present else through error
        if not os.path.exists(shard_dir):
            raise ValueError(f"Shard directory not found: {shard_dir}")
        try:
            # Get the base filename from the file path
            base = os.path.basename(file_path)
            # Iterate over the possible shard file extensions
            for ext in [".index", ".csv", ".npy"]:
                # Construct the full path for each shard file
                fpath = os.path.join(shard_dir, base + ext)
                # If the file exists, remove it
                if os.path.exists(fpath):
                    os.remove(fpath)
                else:
                    raise FileNotFoundError(f"Shard file not found: {fpath}")
        except Exception as e:
            raise RuntimeError(f"Error deleting shard files for file '{file_path}': {e}") from e

    def load_merged_index(self, force=False, merged_index_path=None, merged_metadata_path=None):
        """
        Loads the merged FAISS index and merged metadata CSV into memory.

        Args:
            force (bool, optional): If True, reload even if already loaded. Defaults to False.
            merged_index_path (str, optional): Path to the merged index file. Defaults to None.
            merged_metadata_path (str, optional): Path to the merged metadata file. Defaults to None.

        Returns:
            dict: Contains 'index' (FAISS index) and 'metadata' (pandas.DataFrame).

        Raises:
            FileNotFoundError: If merged index or metadata file not found.
            RuntimeError: If an error occurs while loading.
        """
        try:
            # If not already loaded (or if forced), attempt to load from disk
            if getattr(self, "merged_index", None) is None or force:
                # Ensure the merged index file exists before attempting to read
                if not os.path.exists(merged_index_path):
                    raise FileNotFoundError(f"Merged index not found: {merged_index_path}")
                # Ensure the merged metadata CSV exists before attempting to read
                if not os.path.exists(merged_metadata_path):
                    raise FileNotFoundError(f"Merged metadata not found: {merged_metadata_path}")

                # Read the FAISS index from disk into memory
                self.merged_index = faiss.read_index(merged_index_path)
                # Load the merged metadata CSV into a pandas DataFrame
                self.merged_metadata_df = pd.read_csv(merged_metadata_path)

            # Return a convenient dictionary containing both loaded objects
            result = {"index": self.merged_index, "metadata": self.merged_metadata_df}
            # Return the loaded merged index and metadata
            return result
        except Exception as e:
            # Wrap and re-raise any error as a RuntimeError for callers to handle
            raise RuntimeError(f"Error loading merged index or metadata: {e}") from e

    def get_embedding(self, text):
        """
        Returns an embedding vector for the provided text.

        Args:
            text (str): Input text to embed.

        Returns:
            np.ndarray: 1D embedding vector (float32).

        Raises:
            RuntimeError: If embedding fails.
        """
        try:
            emb = None
            # Prefer a direct query embedding API if the model provides it.
            # Many embedding providers implement embed_query(text) for single queries.
            if hasattr(self.embedding_model, "embed_query"):
                # Call embed_query with the raw text string.
                emb = self.embedding_model.embed_query(text)
            else:
                # Fallback to embed_documents for single text
                emb = self.embedding_model.embed_documents([text])[0]

            # Convert whatever the model returned into a numpy array of type float32.
            # This ensures compatibility with FAISS which expects float32 vectors.
            emb_array = np.array(emb, dtype=np.float32)
            return emb_array
        except Exception as e:
            # Wrap and re-raise exceptions with contextual information.
            raise RuntimeError(f"Error generating embedding for query: {e}") from e

   
    def get_metadata_by_id(self, vector_id):
        """
        Returns metadata rows for a given vector_id from merged metadata.

        Args:
            vector_id (int): Vector identifier.

        Returns:
            pandas.DataFrame: Matching metadata rows.

        Raises:
            FileNotFoundError: If merged metadata not found.
            RuntimeError: If lookup fails.
        """
        try:
            # Ensure merged metadata is loaded into memory; loadMergedIndex will set merged_metadata_df
            if getattr(self, "merged_metadata_df", None) is None:
                self.load_merged_index()

            # Normalize vector_id to integer for comparison with stored IDs
            vid = int(vector_id)

            # Select rows from the merged metadata DataFrame that match the vector id
            rows = self.merged_metadata_df[self.merged_metadata_df["vector_id"] == vid]

            # Return the matching DataFrame (may be empty if id not found)
            result = rows
            # Return metadata rows for the requested vector id
            return result
        except FileNotFoundError:
            # Propagate missing file errors so caller can handle them explicitly
            raise
        except Exception as e:
            # Wrap other exceptions with contextual information
            raise RuntimeError(f"Error fetching metadata for vector_id {vector_id}: {e}") from e

    def list_indexed_files(self, shard_dir):
        """
        Returns a list of basenames for files currently indexed as shards.

        Returns:
            List[str]: Basenames of indexed files (without extension).

        Raises:
            RuntimeError: If directory scanning fails.
        """
        try:
            basenames = []
            for fname in os.listdir(shard_dir):
                if fname.endswith(".csv"):
                    basenames.append(fname.replace(".csv", ""))
            result = basenames
            # Return basenames of indexed shard files
            return result
        except Exception as e:
            raise RuntimeError(f"Error listing indexed files: {e}") from e

    def merge_all_shards(self, shard_dir, merged_index_path, merged_metadata_path):
        """
        Merges all shard indices and metadata into a single index and metadata file.
        This version re-encodes chunks from metadata to avoid FAISS reconstruction issues.

        Args:
            shard_dir (str): Path to the shard directory.
            merged_index_path (str): Path to save the merged index.
            merged_metadata_path (str): Path to save the merged metadata.

        Raises:
            RuntimeError: If an error occurs during merging.
        """
        # Check if directory present else throw error
        if not os.path.exists(shard_dir):
            raise ValueError(f"Shard directory not found: {shard_dir}")

        try:
            # Create a new FAISS HNSW index for merging all shards
            merged_index = faiss.IndexHNSWFlat(self.dim, 32)

            # Wrap the index with IndexIDMap to allow custom vector IDs
            merged_id_index = faiss.IndexIDMap(merged_index)

            # List to collect metadata DataFrames from all shards
            merged_metadata = []

            # Iterate through all files in the shard directory
            for fname in os.listdir(shard_dir):
                # Process only files with .csv extension (metadata files)
                if fname.endswith(".csv"):
                    csv_path = os.path.join(shard_dir, fname)
                    # Load metadata for this shard
                    metadata = pd.read_csv(csv_path)
                    if len(metadata) > 0:
                        # Extract chunks from metadata
                        chunks = metadata["chunk"].tolist()
                        # Re-encode chunks to get embeddings
                        embeddings = self.encode_chunks(chunks)
                        # Get the vector IDs from metadata
                        ids = metadata["vector_id"].values.astype(np.int64)
                        # Add the vectors and their IDs to the merged FAISS index
                        merged_id_index.add_with_ids(embeddings, ids)
                        # Append the metadata DataFrame to the list
                        merged_metadata.append(metadata)

            # Save the merged FAISS index to disk
            faiss.write_index(merged_id_index, merged_index_path)
            # Concatenate all metadata DataFrames and save as a single CSV
            if merged_metadata:
                merged_df = pd.concat(merged_metadata, ignore_index=True)
                # Ensure category column exists
                if "category" not in merged_df.columns:
                    merged_df["category"] = None
                merged_df.to_csv(merged_metadata_path, index=False)
            else:
                # Create empty metadata file if no shards found
                empty_df = pd.DataFrame(
                    columns=["vector_id", "file_path", "chunk", "chunk_hash", "category"])
                empty_df.to_csv(merged_metadata_path, index=False)
        except Exception as e:
            raise RuntimeError(f"Error merging all shards: {e}") from e

    def save_shard_index(self, shard_dir, file_path, embeddings, ids):
        """
        Saves the shard index for a file (without numpy file).

        Args:
            shard_dir (str): Path to the shard directory.
            file_path (str): Path to the file.
            embeddings (np.ndarray): Array of embedding vectors.
            ids (List[int]): List of vector IDs.

        Raises:
            ValueError: If shard directory not found.
            RuntimeError: If an error occurs while saving the shard index.
        """
        # check if directory present else through error
        if not os.path.exists(shard_dir):
            raise ValueError(f"Shard directory not found: {shard_dir}")

        try:
            # Create a FAISS HNSW index for the given embedding dimension
            index = faiss.IndexHNSWFlat(self.dim, 32)
            # Wrap the index with IndexIDMap to allow custom vector IDs
            index = faiss.IndexIDMap(index)
            # Add the embeddings to the index with their corresponding IDs
            index.add_with_ids(embeddings, np.array(ids, dtype=np.int64))
            # Get the base filename to use for saving
            base = os.path.basename(file_path)
            # Save the FAISS index to disk (no more .npy file needed)
            faiss.write_index(index, os.path.join(shard_dir, base + ".index"))

        except Exception as e:
            raise RuntimeError(f"Error saving shard index for file '{file_path}': {e}") from e
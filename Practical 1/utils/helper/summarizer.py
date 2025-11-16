"""
Summarization utilities for extracting summaries from retrieved text chunks.

Provides methods for text summarization, key point extraction, and summary formatting.
"""

import time
from typing import List, Dict, Any, Optional
import tiktoken
from app.app import App
from config.constants import Constants
from ref.common.exceptions import CoreException

LOGGER_NAME = "#summarizer"


class Summarizer:
    """
    Utility class for text summarization operations using Azure OpenAI LLM.
    """

    def __init__(self, cache_service):
        """
        Initialize the Summarizer with a cache service for LLM access.

        Args:
            cache_service: CacheService instance for accessing Azure clients.
        """
        self.cache_service = cache_service

    @staticmethod
    def _count_tokens(text: str) -> int:
        """
        Count tokens in text using tiktoken.

        Args:
            text (str): Text to count tokens for.

        Returns:
            int: Number of tokens.
        """
        try:
            enc = tiktoken.get_encoding("cl100k_base")
            tokens = enc.encode(text)
            return len(tokens)
        except Exception as e:
            App.logger.error(LOGGER_NAME, f"Error counting tokens: {e}")
            return 0

    def summarize_text(
        self,
        text: str,
        summary_length: str = "medium",
        style: str = "bullet_points"
    ) -> Dict[str, Any]:
        """
        Summarize provided text using Azure OpenAI LLM.

        Args:
            text (str): Text to summarize.
            summary_length (str): Length of summary ('short', 'medium', 'long').
                                 Defaults to 'medium'.
            style (str): Summary style ('bullet_points', 'paragraph', 'numbered').
                        Defaults to 'bullet_points'.

        Returns:
            dict: Contains 'summary', 'input_tokens', 'output_tokens', 'status', 'error'.

        Raises:
            CoreException: If summarization fails.
        """
        result = {
            "summary": "",
            "input_tokens": 0,
            "output_tokens": 0,
            "status": "failed",
            "error": None
        }

        try:
            start_time = time.time()
            
            # Define length guidelines
            length_map = {
                "short": "2-3 sentences",
                "medium": "5-7 sentences",
                "long": "10-15 sentences"
            }
            length_guide = length_map.get(summary_length, length_map["medium"])

            # Build prompt
            prompt = self._build_summarization_prompt(text, length_guide, style)

            # Count input tokens
            result["input_tokens"] = self._count_tokens(prompt)

            # Call LLM
            chat_client = self.cache_service.get_azure_client("chat")
            messages = [
                {
                    "role": "system",
                    "content": "You are an expert at creating clear, concise summaries of technical documents."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]

            completion = chat_client.chat.completions.create(
                model=Constants.LLM.AZURE_DEPLOYMENT_NAME,
                messages=messages,
                temperature=0.5,
                max_tokens=500
            )

            summary_text = completion.choices[0].message.content.strip()
            result["summary"] = summary_text
            result["output_tokens"] = completion.usage.completion_tokens
            result["status"] = "success"

            duration_ms = (time.time() - start_time) * 1000
            App.logger.info(
                LOGGER_NAME,
                f"Summarization completed in {duration_ms:.2f}ms. "
                f"Input: {result['input_tokens']}, Output: {result['output_tokens']}"
            )

        except Exception as e:
            result["error"] = str(e)
            App.logger.error(LOGGER_NAME, f"Error summarizing text: {e}")
            raise CoreException(e) from e

        return result

    def extract_key_points(
        self,
        text: str,
        max_points: int = 5
    ) -> Dict[str, Any]:
        """
        Extract key points from text.

        Args:
            text (str): Text to extract key points from.
            max_points (int): Maximum number of key points. Defaults to 5.

        Returns:
            dict: Contains 'key_points' (list), 'input_tokens', 'output_tokens', 'status'.
        """
        result = {
            "key_points": [],
            "input_tokens": 0,
            "output_tokens": 0,
            "status": "failed",
            "error": None
        }

        try:
            prompt = f"""Extract up to {max_points} key points from the following text.
Format as a numbered list (1. 2. 3. etc).
Be concise - each point should be 1-2 sentences.

Text:
{text}

Key Points:"""

            result["input_tokens"] = self._count_tokens(prompt)

            chat_client = self.cache_service.get_azure_client("chat")
            messages = [
                {
                    "role": "system",
                    "content": "Extract key points concisely and clearly."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ]

            completion = chat_client.chat.completions.create(
                model=Constants.LLM.AZURE_DEPLOYMENT_NAME,
                messages=messages,
                temperature=0.5,
                max_tokens=300
            )

            response_text = completion.choices[0].message.content.strip()
            # Parse numbered list
            points = [
                line.strip().lstrip('0123456789. ')
                for line in response_text.split('\n')
                if line.strip() and any(c.isalpha() for c in line)
            ]
            result["key_points"] = points[:max_points]
            result["output_tokens"] = completion.usage.completion_tokens
            result["status"] = "success"

        except Exception as e:
            result["error"] = str(e)
            App.logger.error(LOGGER_NAME, f"Error extracting key points: {e}")
            raise CoreException(e) from e

        return result

    def summarize_chunks(
        self,
        chunks: List[str],
        summary_length: str = "short"
    ) -> Dict[str, Any]:
        """
        Summarize multiple text chunks into a cohesive summary.

        Args:
            chunks (List[str]): List of text chunks to summarize.
            summary_length (str): Length of summary. Defaults to 'short'.

        Returns:
            dict: Contains 'summary', 'input_tokens', 'output_tokens', 'status'.
        """
        result = {
            "summary": "",
            "input_tokens": 0,
            "output_tokens": 0,
            "status": "failed",
            "error": None
        }

        try:
            # Combine chunks with clear separators
            combined_text = "\n\n---\n\n".join(chunks)

            # If combined text is too long, take first N chunks
            max_chars = 4000
            if len(combined_text) > max_chars:
                combined_text = combined_text[:max_chars] + "..."
                App.logger.warning(LOGGER_NAME, "Combined text truncated to fit token limits")

            # Use summarize_text
            return self.summarize_text(combined_text, summary_length, "paragraph")

        except Exception as e:
            result["error"] = str(e)
            App.logger.error(LOGGER_NAME, f"Error summarizing chunks: {e}")
            raise CoreException(e) from e

    @staticmethod
    def _build_summarization_prompt(
        text: str,
        length: str,
        style: str
    ) -> str:
        """
        Build a summarization prompt for the LLM.

        Args:
            text (str): Text to summarize.
            length (str): Length guideline (e.g., "5-7 sentences").
            style (str): Style preference.

        Returns:
            str: Formatted prompt.
        """
        style_instructions = {
            "bullet_points": "Format the summary as bullet points, one key idea per bullet.",
            "paragraph": "Format the summary as a flowing paragraph.",
            "numbered": "Format the summary as a numbered list."
        }

        instruction = style_instructions.get(style, style_instructions["bullet_points"])

        return f"""Summarize the following text in approximately {length}.
{instruction}
Focus on the main ideas and important details.
Omit redundant information.

Text:
{text}

Summary:"""

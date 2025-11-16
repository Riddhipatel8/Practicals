"""Utilities for image operations, including base64 conversion, resizing, and OCR.

This module provides an Image helper class for handling image files, conversions,
and text extraction using Azure Computer Vision. It aims to be pylint-friendly by
using explicit typing, snake_case naming, and avoiding broad exception handlers.
"""

import base64
import io
import os
import time
from typing import Tuple

import fitz  # pylint: disable=import-error
from PIL import Image as PILImage  # pylint: disable=import-error

try:
    from azure.cognitiveservices.vision.computervision.models import OperationStatusCodes  # pylint: disable=import-error
except ImportError:
    OperationStatusCodes = None


class Image:
    """Handles image operations like conversion, resizing, and OCR."""

    def __init__(self) -> None:
        """Initializes the Image class."""
        # No initialization required
        return None

    @staticmethod
    def to_base64(image_path: str) -> str:
        """Convert an image to base64 format.

        Args:
            image_path: Path to the image file.

        Returns:
            Base64-encoded string of the image.

        Raises:
            FileNotFoundError: If the image file does not exist.
            ValueError: If encoding the image fails.
        """
        try:
            # Validate file exists
            if not os.path.exists(image_path):
                raise FileNotFoundError(f"Image file not found: {image_path}")

            with open(image_path, "rb") as image_file:
                base64_encoded = base64.b64encode(image_file.read()).decode("utf-8")

            return "data:image/jpeg;base64," + base64_encoded
        except (OSError, ValueError) as exc:
            raise ValueError(f"Image encoding failed: {str(exc)}") from exc

    @staticmethod
    def from_base64(base64_string: str, output_path: str) -> None:
        """Convert a base64 string back to an image and save it.

        Args:
            base64_string: Base64-encoded string of the image.
            output_path: Path to save the decoded image.

        Raises:
            ValueError: If decoding or saving the image fails.
        """
        try:
            # Remove the prefix if present
            if base64_string.startswith("data:image"):
                base64_string = base64_string.split(",")[1]

            image_data = base64.b64decode(base64_string)
            with open(output_path, "wb") as output_file:
                output_file.write(image_data)
        except (ValueError, OSError) as exc:
            raise ValueError(f"Image decoding failed: {str(exc)}") from exc

    @staticmethod
    def resize(image_path: str, output_path: str, size: Tuple[int, int]) -> None:
        """Resize an image to the specified dimensions.

        Args:
            image_path: Path to the image file.
            output_path: Path to save the resized image.
            size: New dimensions as (width, height).

        Raises:
            OSError: If resizing the image fails.
        """
        try:
            with PILImage.open(image_path) as img:
                img = img.resize(size)
                img.save(output_path)
        except OSError as exc:
            raise OSError(f"Image resizing failed: {str(exc)}") from exc

    @staticmethod
    def get_dimensions(image_path: str) -> Tuple[int, int]:
        """Retrieve the dimensions of an image.

        Args:
            image_path: Path to the image file.

        Returns:
            Dimensions of the image as (width, height).

        Raises:
            OSError: If retrieving dimensions fails.
        """
        try:
            with PILImage.open(image_path) as img:
                return img.size
        except OSError as exc:
            raise OSError(f"Failed to get image dimensions: {str(exc)}") from exc

    @staticmethod
    def convert_format(image_path: str, output_path: str, output_format: str) -> None:
        """Convert an image to a specified format.

        Args:
            image_path: Path to the image file.
            output_path: Path to save the converted image.
            output_format: Desired format (e.g., 'JPEG', 'PNG').

        Raises:
            OSError: If converting the image format fails.
        """
        try:
            with PILImage.open(image_path) as img:
                img.save(output_path, format=output_format)
        except OSError as exc:
            raise OSError(f"Image format conversion failed: {str(exc)}") from exc

    def extract_text_from_image(self, page: fitz.Page, computervision_client) -> str:
        """Extract text from a scanned PDF page using Azure Computer Vision.

        Args:
            page: A page from a PDF document.
            computervision_client: Azure Vision client object.

        Returns:
            Extracted text from the scanned page.
        """
        try:
            pix = page.get_pixmap(dpi=300)
            img_bytes = pix.tobytes("png")
            img_stream = io.BytesIO(img_bytes)

            read_response = computervision_client.read_in_stream(img_stream, raw=True)
            operation_location = read_response.headers["Operation-Location"]
            operation_id = operation_location.split("/")[-1]

            while True:
                result = computervision_client.get_read_result(operation_id)
                if result.status not in ['notStarted', 'running']:
                    break
                time.sleep(1)

            extracted_text = []
            if OperationStatusCodes and result.status == OperationStatusCodes.succeeded:
                for page_result in result.analyze_result.read_results:
                    for line in page_result.lines:
                        extracted_text.append(line.text)

            return "\n".join(extracted_text)

        except (OSError, ValueError, AttributeError) as exc:
            return f"Error extracting text from scanned page: {exc}"


# Backwards-compatible aliases for callers using the old method names
Image.toBase64 = Image.to_base64
Image.fromBase64 = Image.from_base64
Image.getDimensions = Image.get_dimensions
Image.convertFormat = Image.convert_format
Image.extractTextFromImage = Image.extract_text_from_image
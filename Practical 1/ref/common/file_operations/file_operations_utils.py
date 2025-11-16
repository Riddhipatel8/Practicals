"""Utilities for file operations, including image validation, cleanup, and base64 decoding.

This module provides helper functions for handling images, files, and PDF-related operations.
It aims to be pylint-friendly by using explicit typing, snake_case naming, and avoiding broad
exception handlers where possible.
"""

import io
import os
import base64
from typing import List, Any
from PIL import Image


class FileOperationsUtils:
    """Utility class for file operations."""

    def __init__(self) -> None:
        """Initialize the FileOperationsUtils class."""
        # No initialization required
        return None

    @staticmethod
    def is_valid_image(img_bytes: bytes, xref: int, page: Any) -> bool:
        """Determine whether an image should be included based on heuristics.

        Args:
            img_bytes: The image data in bytes.
            xref: The reference ID of the image in the PDF.
            page: The PDF page object containing the image.

        Returns:
            True if the image is valid based on heuristics, False otherwise.
        """
        try:
            valid = True

            # Reject very small byte payloads (likely not useful images)
            if len(img_bytes) < 1024:
                valid = False

            # Load image from bytes for inspection
            img = None
            width = height = 0
            if valid:
                if Image is None:
                    raise ImportError("PIL is required for image validation")
                img = Image.open(io.BytesIO(img_bytes))
                width, height = img.size

            # Reject images with very small dimensions
            if valid and (width < 50 or height < 50):
                valid = False

            # Reject extremely narrow tall or short wide slivers
            if valid and ((width < 10 and height > 100) or (height < 10 and width > 100)):
                valid = False

            # Convert to grayscale for brightness / contrast analysis
            pixels: List[int] = []
            avg_brightness = 0.0
            brightness_range = 0
            if valid:
                img_gray = img.convert('L')
                pixels = list(img_gray.getdata())

                # Compute basic brightness statistics
                avg_brightness = sum(pixels) / len(pixels)
                brightness_range = max(pixels) - min(pixels)

                # Reject images that are almost entirely black or white
                if avg_brightness < 15 and brightness_range < 30:
                    valid = False
                if avg_brightness > 240 and brightness_range < 20:
                    valid = False
                # Reject images with extremely low dynamic range
                if brightness_range < 5:
                    valid = False

                # Compute contrast (standard deviation). Low contrast likely not useful.
                mean = avg_brightness
                variance = sum((pixel - mean) ** 2 for pixel in pixels) / len(pixels)
                std_dev = variance ** 0.5
                if std_dev < 10:
                    valid = False

            # Use PDF page metadata to get image placement and size heuristics
            if valid:
                rects = page.get_image_rects(xref)
                if rects:
                    rect = rects[0]
                    # Reject images appearing in header/footer zones
                    if FileOperationsUtils._is_image_in_header_footer(rect, page):
                        valid = False

                    page_width = page.rect.width
                    page_height = page.rect.height
                    img_width = rect.width
                    img_height = rect.height

                    # Reject images that are tiny relative to the page
                    if (img_width < page_width * 0.05 or img_height < page_height * 0.05) and \
                       (img_width * img_height < page_width * page_height * 0.01):
                        valid = False

                    # Reject extreme aspect ratios (very long banners or thin lines)
                    aspect_ratio = img_width / img_height if img_height else 0
                    if aspect_ratio > 10 or aspect_ratio < 0.1:
                        valid = False

            # Check color variety: images with too few unique colors are likely uninformative
            if valid and img:
                unique_colors = len(set(img.getdata()))
                if unique_colors < min(10, width * height * 0.01):
                    valid = False

            # Single return at function end
            return valid

        except (OSError, ValueError, ImportError):  # pylint: disable=try-except-raise
            # Propagate exceptions to caller for handling/logging
            raise

    @staticmethod
    def cleanup_extracted_images(image_paths: List[str]) -> None:
        """Delete the specified image files from the filesystem.

        Args:
            image_paths: List of file paths to the images to be deleted.

        Raises:
            OSError: If file removal fails.
        """
        # Iterate over each provided path and attempt removal
        for img_path in image_paths:
            try:
                # Skip empty or None entries
                if not img_path:
                    continue

                # Only attempt removal if the path exists and is a file
                if os.path.exists(img_path) and os.path.isfile(img_path):
                    os.remove(img_path)
            except OSError:  # pylint: disable=try-except-raise
                # Re-raise so caller can handle or log the error
                raise

    @staticmethod
    def _is_image_in_header_footer(rect: Any, page: Any) -> bool:
        """Detect if an image lies in the header or footer region of a PDF page.

        Args:
            rect: The rectangle bounding the image on the page.
            page: The PDF page object.

        Returns:
            True if the image is in the header or footer, False otherwise.
        """
        # Determine page height and compute header/footer thresholds
        page_height = page.rect.height
        # Treat top 10% of the page as header and bottom 10% as footer
        top_threshold = page_height * 0.1
        bottom_threshold = page_height * 0.9

        # If the image's top edge is above the header threshold or its bottom edge
        # is below the footer threshold, consider it part of header/footer.
        result = rect.y0 < top_threshold or rect.y1 > bottom_threshold
        return result

    @staticmethod
    def base64_to_file(file_name: str, file_content_b64: str, save_dir: str) -> bool:
        """Decode a base64-encoded file content and save it to the specified directory.

        Args:
            file_name: Name of the file to be saved.
            file_content_b64: Base64-encoded content of the file.
            save_dir: Directory where the file will be saved.

        Returns:
            True if the file was saved successfully.

        Raises:
            FileNotFoundError: If the save directory does not exist.
            ValueError: If base64 decoding fails.
        """
        # Check save dir exists else raise error
        if not os.path.exists(save_dir):
            raise FileNotFoundError(f"Save directory does not exist: {save_dir}")

        try:
            # Sanitize filename
            safe_filename = file_name.replace("..", "").replace("/", "_").replace("\\", "_")
            file_path = os.path.join(save_dir, safe_filename)

            # Decode and save the file
            with open(file_path, "wb") as file_handle:
                file_handle.write(base64.b64decode(file_content_b64))
            return True
        except (ValueError, OSError):  # pylint: disable=try-except-raise
            raise

    @staticmethod
    def get_file_size(file_path: str) -> float:
        """Get the size of a file in megabytes (MB).

        Args:
            file_path: The path to the file.

        Returns:
            The size of the file in MB, or -1 if the file does not exist.
        """
        try:
            file_size = os.path.getsize(file_path)  # Get file size in bytes
            return file_size / (1024 * 1024)  # Convert to MB
        except OSError:  # pylint: disable=try-except-raise
            raise


# Backwards-compatible aliases for callers using the old method names
FileOperationsUtils.isValidImage = FileOperationsUtils.is_valid_image
FileOperationsUtils.cleanupExtractedImages = FileOperationsUtils.cleanup_extracted_images
FileOperationsUtils.base64tofile = FileOperationsUtils.base64_to_file
FileOperationsUtils.getFileSize = FileOperationsUtils.get_file_size

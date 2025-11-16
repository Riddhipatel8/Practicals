"""
Module for handling PDF operations, including text and image extraction.
"""
import fitz
import uuid
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional
import re  # Added for regex-based hyperlink extraction
from .file_operations_utils import FileOperationsUtils


class PDF: # pylint: disable=too-few-public-methods
    """
    PDF class to handle page-wise PDF extraction, distinguishing between
    searchable and scanned pages. Extracts text and images per page.
    """

    def __init__(self):
        """
        Initializes the PDF class.
        """
        self.image_hashes = set()

    def extract_content(
        self,
        pdf_path: str,
        images_dir: str,
        skip_pages: Optional[List[int]] = None,
        skip_header_footer_images: bool = False,
        cleanup_images_after_processing: bool = False
    ) -> Dict[str, Any]:
        """
        Extracts text and images from the PDF page by page.

        Args:
            pdf_path (str): Path to the PDF file.
            images_dir (str): Directory path to store extracted images.
            skip_pages (Optional[List[int]]): List of page numbers to skip
                (1-based index).
            skip_header_footer_images (bool): Whether to skip header/footer
                images.
            cleanup_images_after_processing (bool): Whether to clean up
                images after processing.

        Returns:
            Dict[str, Any]: Dictionary containing page-wise text, all image
                metadata, hyperlinks, tables, and extraction metadata.

        Raises:
            ValueError: If required data (e.g., text or images) is not found.
            FileNotFoundError: If PDF file or images directory is not found.
        """
        try:
            # Check if PDF file exists
            if not Path(pdf_path).is_file():
                raise FileNotFoundError(f"PDF file not found: {pdf_path}")

            # Check if the image directory exists, else raise an error
            images_dir_path = Path(images_dir)
            if not images_dir_path.exists():
                raise FileNotFoundError(
                    f"Images directory not found: {images_dir}"
                )

            # Open the PDF file
            doc = fitz.open(pdf_path)

            if skip_pages is None:
                skip_pages = []

            result = {
                "text": {},
                "images": [],
                "hyperlinks": [],  # Added to store extracted hyperlinks
                "tables": [],
                "metadata": {
                    "pages_ocr": 0,
                    "pages_normal": 0,
                    "characters_normal": 0
                }
            }

            for i, page in enumerate(doc):
                page_number = i + 1
                if page_number in skip_pages:
                    continue  # Skip the specified pages

                # Get all text blocks with their vertical position
                blocks = page.get_text("blocks")
                text_blocks = []
                normal_char_count = 0
                image_counter = 0
                for block in blocks:
                    block_text = block[4].strip()
                    if block_text:
                        text_blocks.append({
                            "type": "text",
                            "content": block_text,
                            "y": block[1]
                        })
                        normal_char_count += len(block_text)

                # Updated: Combine all text blocks and run regex on combined text for robust link extraction
                combined_text = " ".join([block["content"] for block in text_blocks if block["content"]])
                all_hyperlinks = []
                # Improved regex patterns
                url_patterns = [
                    r"https?://\S+",
                    r"www\.\S+",
                    r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
                ]
                for pattern in url_patterns:
                    for match in re.findall(pattern, combined_text):
                        all_hyperlinks.append({
                            "page": page_number,
                            "uri": match,
                            "from_text_block": True,
                            "block_y": None
                        })

                # Extract hyperlinks (existing explicit annotation extraction)
                links = page.get_links()
                for link in links:
                    bbox = link.get("from")
                    uri = link.get("uri", "")
                    if bbox and uri:
                        all_hyperlinks.append({
                            "page": page_number,
                            "uri": uri,
                            "from_text_block": False,
                            "bbox": [bbox.x0, bbox.y0, bbox.x1, bbox.y1]
                        })

                result["hyperlinks"].extend(all_hyperlinks)

                # Extract images and their positions
                images_info = []
                for img in page.get_images(full=True):
                    try:
                        xref = img[0]
                        base_image = doc.extract_image(xref)
                        img_bytes = base_image["image"]

                        if skip_header_footer_images:
                            if not FileOperationsUtils.isValidImage(
                                img_bytes, xref, page
                            ):
                                continue

                        img_hash = hashlib.md5(img_bytes).hexdigest()
                        if img_hash in self.image_hashes:
                            continue
                        self.image_hashes.add(img_hash)

                        image_counter += 1
                        ext = base_image.get("ext", "png")
                        filename = f"page{i+1}_img{image_counter}.{ext}"
                        img_path = images_dir_path / filename

                        with open(img_path, "wb") as img_file:
                            img_file.write(img_bytes)

                        # Get image position (Y coordinate)
                        rects = page.get_image_rects(xref)
                        y = rects[0].y0 if rects else 0

                        img_uid = str(uuid.uuid4())
                        images_info.append({
                            "uid": img_uid,
                            "page": i + 1,
                            "path": str(img_path),
                            "width": base_image.get("width"),
                            "height": base_image.get("height"),
                            "y": y
                        })
                    except Exception:
                        continue  # skip bad image

                # Extract text (OCR)
                page_text = ""
                if not self._is_page_searchable(page):
                    result["metadata"]["pages_ocr"] += 1
                else:
                    result["metadata"]["pages_normal"] += 1
                    result["metadata"]["characters_normal"] += normal_char_count

                # If no text blocks (e.g. OCR), treat as a single block
                if not text_blocks:
                    if page_text.strip():
                        text_blocks = [{
                            "type": "text",
                            "content": page_text.strip(),
                            "y": 0
                        }]

                # Merge text blocks and images by Y position (top to bottom)
                all_items = text_blocks.copy()
                for img in images_info:
                    all_items.append({
                        "type": "image",
                        "content": f"![{img['uid']}]",
                        "y": img["y"],
                        "uid": img["uid"]
                    })
                # Add explicit hyperlinks as inline items (re-added inline insertion)
                for link in all_hyperlinks:
                    if not link["from_text_block"] and "bbox" in link:
                        bbox = link["bbox"]
                        all_items.append({
                            "type": "hyperlink",
                            "content": f"[{link['uri']}]({link['uri']})",
                            "y": bbox[1]  # Use y0 from bbox for vertical position
                        })
                all_items.sort(key=lambda x: x["y"])

                # Build the page content
                merged_content = ""
                for item in all_items:
                    if item["type"] == "text":
                        merged_content += item["content"] + "\n\n"
                    elif item["type"] == "image":
                        merged_content += f"{item['content']}\n\n"
                    elif item["type"] == "hyperlink":
                        merged_content += item["content"] + "\n\n"

                result["text"][f"page_{i + 1}"] = merged_content.strip()
                result["images"].extend(images_info)

            if not result["text"] and not result["images"]:
                raise Exception("No text or images found in the PDF.")

            if cleanup_images_after_processing:
                for image in result["images"]:
                    try:
                        Path(image["path"]).unlink()
                    except Exception:
                        pass

            return result

        except Exception as e:
            raise Exception(f"Error during content extraction: {e}")

    def _is_page_searchable(self, page) -> bool:
        """
        Checks if a given PDF page contains searchable text.

        Args:
            page (fitz.Page): PDF page object.

        Returns:
            bool: True if searchable text is present.
        """
        return bool(page.get_text().strip())
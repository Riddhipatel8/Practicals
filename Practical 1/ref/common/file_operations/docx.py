"""Utilities for extracting text, images and tables from DOCX files.

This module provides a Docx helper class to pull structured content out of a
.docx file. It aims to be pylint-friendly by using explicit typing, smaller
helper methods, and avoiding broad exception handlers where possible.
"""

import uuid
from pathlib import Path
import re
from typing import Any, Dict, List, Tuple
from docx import Document as DocxDocument
from .file_operations_utils import FileOperationsUtils


class Docx:  # pylint: disable=too-few-public-methods
    """Handles extraction of text, images, and tables from a DOCX file."""

    def __init__(self) -> None:
        """Initializes the Docx class."""
        # No initialization required at the moment
        return None

    def __is_docx_image_in_header_footer(self, doc: DocxDocument, rel_id: str) -> bool:
        """Return True when the image relationship id appears in any header/footer.

        Access to protected members of python-docx is necessary to detect
        relationship ids. This helper keeps the logic isolated.
        """
        for section in doc.sections:
            if getattr(section, "header", None) and rel_id in section.header._element.xml:  # pylint: disable=protected-access
                return True

            if getattr(section, "footer", None) and rel_id in section.footer._element.xml:  # pylint: disable=protected-access
                return True

        return False

    def __extract_images(
        self,
        doc: DocxDocument,
        images_dir_path: Path,
        skip_header_footer_images: bool,
    ) -> Tuple[Dict[str, Dict[str, str]], List[str], int]:
        """Extract images from the document and return mapping and list.

        Returns image_mapping, extracted_images, and image_count.
        """
        image_mapping: Dict[str, Dict[str, str]] = {}
        extracted_images: List[str] = []
        image_count = 0

        for rel_id in list(doc.part.rels.keys()):
            rel = doc.part.rels[rel_id]
            if "image" not in getattr(rel, "target_ref", ""):
                continue

            try:
                if skip_header_footer_images and self.__is_docx_image_in_header_footer(doc, rel_id):
                    continue

                part = doc.part.related_parts[rel_id]
                ext = part.content_type.split("/")[-1]

                img_filename = f"img_{image_count + 1}.{ext}"
                img_path = images_dir_path / img_filename

                with open(img_path, "wb") as image_file:
                    image_file.write(part.blob)

                img_uid = str(uuid.uuid4())
                image_mapping[rel_id] = {"uid": img_uid, "path": str(img_path)}
                extracted_images.append(str(img_path))
                image_count += 1

            except (KeyError, OSError, AttributeError):
                # Ignore specific failures for individual images and continue
                continue

        return image_mapping, extracted_images, image_count

    def __extract_hyperlinks_from_paragraph(self, para) -> List[str]:
        """Extracts all hyperlinks from a paragraph with improved reliability."""
        hyperlinks = set()
        try:
            # Approach 1: w:hyperlink elements (most reliable for explicit links)
            doc_part = para._parent.part
            hyperlink_elements = para._element.findall('.//w:hyperlink', namespaces={
                'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
            })
            for hyperlink_element in hyperlink_elements:
                rel_id = hyperlink_element.get(
                    '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
                # Standard external hyperlink with relationship
                if rel_id and rel_id in doc_part.rels:
                    rel = doc_part.rels[rel_id]
                    if getattr(rel, 'target_ref', None):
                        hyperlinks.add(rel.target_ref)
                # Anchor-only hyperlink (e.g., within-document bookmarks)
                anchor = hyperlink_element.get(
                    '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}anchor')
                if anchor:
                    hyperlinks.add(f'#{anchor}')

            # Approach 2: Word field codes (for old-style hyperlinks)
            for fldChar in para._element.findall('.//w:fldChar', namespaces={'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}):
                # Look for HYPERLINK in field code instructions
                for instr_text in para._element.findall('.//w:instrText', namespaces={'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}):
                    if instr_text.text and 'HYPERLINK' in instr_text.text:
                        url_match = re.search(r'HYPERLINK\s+"([^"]+)"', instr_text.text)
                        if url_match:
                            hyperlinks.add(url_match.group(1))

            # Approach 3: Simple regex-text-based URLs (fallback)
            text = para.text
            if text:
                url_patterns = [
                    r'https?://[^\s<>"{}|\\^`\[\]]+',
                    r'www\.[^\s<>"{}|\\^`\[\]]+',
                    r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',
                ]
                for pattern in url_patterns:
                    matches = re.findall(pattern, text)
                    for match in matches:
                        hyperlinks.add(match)
        except Exception:
            pass  # Be conservative; only fail silently for extraction

        return list(hyperlinks)


    def __process_body_elements(
        self,
        doc: DocxDocument,
        image_mapping: Dict[str, Dict[str, str]],
    ) -> Tuple[List[Dict[str, Any]], int, int, int]:
        """Process the document body elements and extract paragraphs/tables.

        Returns document_elements, word_count, character_count, table_count.
        """
        document_elements: List[Dict[str, Any]] = []
        word_count = 0
        character_count = 0
        table_count = 0

        try:
            body_elements = list(
                doc._body._element)  # pylint: disable=protected-access
            element_index = 0

            for body_element in body_elements:
                if body_element.tag.endswith("}p"):
                    for _, para in enumerate(doc.paragraphs):
                        if para._element == body_element:  # pylint: disable=protected-access
                            para_text = para.text

                            # Extract hyperlinks from the paragraph
                            hyperlinks = self.__extract_hyperlinks_from_paragraph(para)

                            for rel_id, img_info in image_mapping.items():
                                if rel_id in para._element.xml:  # pylint: disable=protected-access
                                    if para_text.strip():
                                        para_text += f" ![{img_info['uid']}]"
                                    else:
                                        para_text = f"![{img_info['uid']}]"

                            # Append hyperlinks to the text
                            if hyperlinks:
                                link_str = " [Link: " + ", ".join(hyperlinks) + "]"
                                para_text += link_str

                            if para_text.strip():
                                word_count += len(para.text.split())
                                character_count += len(para.text)
                                document_elements.append(
                                    {
                                        "type": "paragraph",
                                        "index": element_index,
                                        "content": para_text,
                                    }
                                )
                            element_index += 1
                            break

                elif body_element.tag.endswith("}tbl"):
                    for _, table in enumerate(doc.tables):
                        if table._element == body_element:  # pylint: disable=protected-access
                            table_count += 1
                            table_uid = str(uuid.uuid4())

                            table_content: List[List[str]] = []
                            for row in table.rows:
                                row_text: List[str] = []
                                for cell in row.cells:
                                    cell_text = cell.text.strip()
                                    # Extract hyperlinks from table cells
                                    hyperlinks = []
                                    for para in cell.paragraphs:
                                        hyperlinks.extend(self.__extract_hyperlinks_from_paragraph(para))
                                    if hyperlinks:
                                        cell_text += " [Link: " + ", ".join(hyperlinks) + "]"
                                    row_text.append(cell_text)
                                table_content.append(row_text)

                            document_elements.append(
                                {
                                    "type": "table",
                                    "index": element_index,
                                    "content": f"[TABLE:{table_uid}]",
                                    "uid": table_uid,
                                    "table_content": table_content,
                                }
                            )

                            element_index += 1
                            break

        except (AttributeError, IndexError) as exc:
            # Let caller handle fallback processing if the direct body parsing fails
            raise exc

        return document_elements, word_count, character_count, table_count

    def __process_fallback(self, doc: DocxDocument, image_mapping: Dict[str, Dict[str, str]]) -> Tuple[List[Dict[str, Any]], int, int, int]:
        """Fallback processing when the direct body element parsing fails.

        Returns document_elements, word_count, character_count, table_count.
        """
        document_elements: List[Dict[str, Any]] = []
        word_count = 0
        character_count = 0
        table_count = 0

        para_idx = 0
        for para in doc.paragraphs:
            para_text = para.text

            # Extract hyperlinks from the paragraph
            hyperlinks = self.__extract_hyperlinks_from_paragraph(para)

            for rel_id, img_info in image_mapping.items():
                if rel_id in para._element.xml:
                    # pylint: disable=protected-access
                    if para_text.strip():
                        para_text += f" ![{img_info['uid']}]"
                    else:
                        para_text = f"![{img_info['uid']}]"

            # Append hyperlinks to the text
            if hyperlinks:
                link_str = " [Link: " + ", ".join(hyperlinks) + "]"
                para_text += link_str

            if para_text.strip():
                word_count += len(para.text.split())
                character_count += len(para.text)
                document_elements.append(
                    {
                        "type": "paragraph",
                        "index": para_idx,
                        "content": para_text,
                    }
                )
                para_idx += 1

        for table_idx, table in enumerate(doc.tables):
            table_count += 1
            table_uid = str(uuid.uuid4())

            estimated_pos = para_idx + table_idx

            table_content: List[List[str]] = []
            for row in table.rows:
                row_text: List[str] = []
                for cell in row.cells:
                    cell_text = cell.text.strip()
                    # Extract hyperlinks from table cells
                    hyperlinks = []
                    for para in cell.paragraphs:
                        hyperlinks.extend(self.__extract_hyperlinks_from_paragraph(para))
                    if hyperlinks:
                        cell_text += " [Link: " + ", ".join(hyperlinks) + "]"
                    row_text.append(cell_text)
                table_content.append(row_text)

            document_elements.append(
                {
                    "type": "table",
                    "index": estimated_pos,
                    "content": f"[TABLE:{table_uid}]",
                    "uid": table_uid,
                    "table_content": table_content,
                }
            )

        return document_elements, word_count, character_count, table_count

    def extract_content(
        self,
        docx_path: str,
        images_dir: str,
        skip_header_footer_images: bool = True,
        cleanup_images_after_processing: bool = True,
    ) -> Dict[str, Any]:
        """Extract content from the DOCX and return structured result."""
        images_dir_path = Path(images_dir)
        if not images_dir_path.exists():
            raise FileNotFoundError(
                f"Images directory not found: {images_dir}")

        image_mapping: Dict[str, Dict[str, str]]
        extracted_images: List[str]
        image_count = 0

        try:
            doc = DocxDocument(docx_path)

            result: Dict[str, Any] = {
                "text": {}, "images": [], "tables": [], "metadata": {}}

            (image_mapping, extracted_images, image_count) = self.__extract_images(
                doc, images_dir_path, skip_header_footer_images
            )

            try:
                document_elements, word_count, character_count, table_count = self.__process_body_elements(
                    doc, image_mapping
                )
            except (AttributeError, IndexError):
                document_elements, word_count, character_count, table_count = self.__process_fallback(
                    doc, image_mapping
                )

            if not document_elements:
                raise ValueError("No content found in the DOCX file.")

            document_elements.sort(key=lambda x: x["index"])

            combined_text = "\n\n".join(item["content"]
                                        for item in document_elements).strip()

            result["text"] = {"content": combined_text}
            result["tables"] = [  # collect table entries from document_elements
                {"uid": item.get("uid"), "content": item.get("table_content")} for item in document_elements if item.get("type") == "table"
            ]

            result["images"] = [  # map images for returned result
                {"uid": info["uid"], "path": info["path"]} for info in image_mapping.values()
            ]

            metadata = {
                "word_count": word_count,
                "character_count": character_count,
                "table_count": table_count,
                "image_count": image_count,
            }

            result["metadata"] = metadata

            return result

        except Exception:
            if cleanup_images_after_processing and extracted_images:
                FileOperationsUtils.cleanupExtractedImages(extracted_images)
            raise
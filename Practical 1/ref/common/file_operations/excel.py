"""Utilities for extracting text, images and tables from Excel files.
 
This module provides an Excel helper class to pull structured content out of
.csv, .xlsx, and .xls files. It aims to be pylint-friendly by using explicit
typing, smaller helper methods, and avoiding broad exception handlers where
possible.
"""
 
import csv
import os
import uuid
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Tuple
 
from .file_operations_utils import FileOperationsUtils
 
 
class Excel:
    """Handles extraction of text, images, and tables from Excel files."""
 
    def __init__(self) -> None:
        """Initializes the Excel class."""
        # Try to import openpyxl's load_workbook function. If openpyxl is not
        # available we set the variable to None so other methods can check and
        # raise a clear ImportError when .xlsx/.xls handling is attempted.
        try:
            from openpyxl import load_workbook  # pylint: disable=import-outside-toplevel
        except ImportError:
            load_workbook = None
 
        # Store the loader on the instance for use by _extract_xlsx_content.
        self._load_workbook = load_workbook
        self.image_dir: Path
        self.file_path: str
        self.cleanup_images_after_processing: bool
 
    @property
    def version(self) -> str:
        """Return the version of this Excel utility class."""
        return "1.0.0"
 
    def extract_content(
        self,
        file_path: str,
        images_dir: str,
        cleanup_images_after_processing: bool = True,
    ) -> Dict[str, Any]:
        """Extract content from the Excel file and return sheet-wise results."""
        # Validate required parameters
        if not file_path:
            raise ValueError("File path is required.")
 
        # Check if the image directory exists, else raise an error
        self.image_dir = Path(images_dir)
        if not self.image_dir.exists():
            raise FileNotFoundError(f"Images directory not found: {images_dir}")
 
        # Store file path and prepare image output directory
        self.file_path = file_path
        self.cleanup_images_after_processing = cleanup_images_after_processing
 
        # Determine file extension to decide extraction strategy
        ext = os.path.splitext(self.file_path)[-1].lower()
 
        # New sheet-wise result structure
        result: Dict[str, Any] = {
            "sheets": [],  # list of per-sheet dicts
            "metadata": {}  # aggregated metadata
        }
 
        # Track actual image file paths for possible cleanup on error
        extracted_images: List[str] = []
        try:
            if ext == ".csv":
                # CSV: single-sheet fallback. _extract_csv_content returns (content, tables, meta)
                content, tables, meta = self._extract_csv_content()
 
                sheet_entry = {
                    "name": "sheet_1",
                    "text": content,
                    "images": [],
                    "tables": tables[0]["content"] if tables else [],
                    "metadata": meta,
                }
                result["sheets"].append(sheet_entry)
                # aggregated metadata (CSV is single-sheet)
                result["metadata"] = meta
 
            elif ext in [".xlsx", ".xls"]:
                # XLSX/XLS: use openpyxl-based extractor which returns
                # (text_by_sheet, images, tables, meta)
                text_by_sheet, images, tables, meta = self._extract_xlsx_content()
 
                # Prepare lookup structures: tables is a list in sheet order; images include a sheet name
                images_by_sheet: Dict[str, List[Dict[str, Any]]] = {}
                for img in images:
                    images_by_sheet.setdefault(img.get("sheet"), []).append(img)
 
                # Build per-sheet entries by index (text_by_sheet keys are sheet_1, sheet_2, ...)
                table_count = len(tables)
                for i, (_, text) in enumerate(text_by_sheet.items(), start=1):
                    # try to get the corresponding table entry by index (same order as extractor)
                    if i - 1 < table_count:
                        table_entry = tables[i - 1]
                        table_content = table_entry.get("content", [])
                        sheet_actual_name = table_entry.get("sheet", f"sheet_{i}")
                    else:
                        table_content = []
                        sheet_actual_name = f"sheet_{i}"
 
                    # images for this actual sheet name (may be empty)
                    imgs_for_sheet = images_by_sheet.get(sheet_actual_name, [])
 
                    # per-sheet metadata (row/col lists are in meta if present)
                    row_counts = meta.get("row_counts", [])
                    col_counts = meta.get("column_counts", [])
                    per_sheet_meta = {
                        "row_count": row_counts[i - 1] if i - 1 < len(row_counts) else None,
                        "column_count": col_counts[i - 1] if i - 1 < len(col_counts) else None,
                        "image_count": len(imgs_for_sheet),
                        "table_count": 1 if table_content else 0,
                    }
 
                    sheet_entry = {
                        "name": sheet_actual_name,
                        "text": text,
                        "images": imgs_for_sheet,
                        "tables": table_content,
                        "metadata": per_sheet_meta,
                    }
                    result["sheets"].append(sheet_entry)
 
                # aggregated metadata as returned by the XLSX extractor
                result["metadata"] = meta
                # track saved image paths for cleanup if needed
                extracted_images = [img["path"] for img in images]
 
            else:
                # Unsupported file types: report gracefully
                raise ValueError(f"Unsupported file extension: {ext}")
 
            # Successful extraction
            return result
 
        except (OSError, ValueError, ImportError) as _:
            # If an error occurs, optionally clean up any extracted image files
            if getattr(self, "cleanup_images_after_processing", False) and extracted_images:
                try:
                    FileOperationsUtils.cleanupExtractedImages(extracted_images)
                except Exception:
                    # ignore cleanup errors but keep raising original exception
                    pass
            # Re-raise the original exception to surface the error to the caller
            raise
 
    def _extract_csv_content(self) -> Tuple[str, List[Dict[str, Any]], Dict[str, Any]]:
        """Extract content from a CSV file.

        Returns:
            tuple: (str, list, dict)
                - Extracted text content as a string.
                - List of tables extracted from the CSV.
                - Metadata including row and column counts.
        """
        # Accumulate a textual representation of the CSV with headers
        content = ""
        # Collect table structures (list of rows) to be returned in tables list
        tables: List[Dict[str, Any]] = []
        # Track numeric metrics for metadata
        row_count = 0
        col_count = 0
        headers = []

        # Open the CSV using utf-8 encoding and Python's csv.reader for robust parsing
        with open(self.file_path, newline="", encoding="utf-8") as csvfile:
            reader = csv.reader(csvfile)
            table: List[List[str]] = []

            for row_idx, row in enumerate(reader):
                row_data = [str(cell) if cell is not None else "" for cell in row]
                if any(cell.strip() for cell in row_data):
                    if row_idx == 0:
                        headers = row_data  # First row as headers
                    else:
                        # Structure as "Header: Value"
                        paired = [f"{headers[i] if i < len(headers) else f'Col{i+1}'}: {cell}" for i, cell in enumerate(row_data)]
                        content += " | ".join(paired) + "\n"
                    table.append(row_data)
                    row_count += 1
                    col_count = max(col_count, len(row_data))

            # If we collected any rows, register the table under a single-sheet name
            if table:
                tables.append({"sheet": "sheet_1", "content": table})

        # Prepare metadata fields analogous to the XLSX extractor
        meta = {
            "sheet_count": 1,
            "row_count": row_count,
            "column_count": col_count,
            "image_count": 0,
            "table_count": len(tables),
        }

        # return the extracted content, tables, and metadata
        return content, tables, meta
 
    def _extract_image(
        self,
        img_data: bytes,
        img_format: str,
        sheet_name: str,
        images: List[Dict[str, Any]],
    ) -> str:
        """Save an image extracted from the workbook and return a generated UID.
 
        Args:
            img_data: Binary image data to save to disk.
            img_format: File extension/format for the image (e.g., 'png', 'jpeg').
            sheet_name: Name of the sheet where the image was found.
            images: List to append the image metadata dict to.
 
        Returns:
            A UUID string uniquely identifying the saved image entry.
        """
        # Compose the final filename including workbook, sheet name and a sequence
        img_filename = f"{sheet_name}_img{len(images) + 1}.{img_format}"
 
        # Full path where the image will be written. self.image_dir is expected to
        img_path = self.image_dir / img_filename
 
        # Write the binary image data to disk. Let IO errors propagate to the
        with open(img_path, "wb") as img_file:
            img_file.write(img_data)
 
        # Generate a UUID to reference the image in textual output or metadata.
        img_uid = str(uuid.uuid4())
 
        # Append a metadata record for the saved image so callers can locate it
        images.append({"uid": img_uid, "sheet": sheet_name, "path": str(img_path)})
 
        # Return the UID so the caller can embed a short reference in rendered text.
        return img_uid
 
    def _extract_xlsx_content(self) -> Tuple[Dict[str, str], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
        """Extract content from an XLSX or XLS file.
 
        Returns:
            tuple: (dict, list, list, dict)
                - Text content organized by sheet.
                - List of images with metadata.
                - List of tables extracted from the file.
                - Metadata including sheet, row, column, and image counts.
        """
        text_by_sheet: Dict[str, str] = {}
        images: List[Dict[str, Any]] = []
        tables: List[Dict[str, Any]] = []
        meta: Dict[str, Any] = {
            "sheet_count": 0,
            "row_counts": [],
            "column_counts": [],
            "image_count": 0,
            "table_count": 0,
        }
        if self._load_workbook is None:
            raise ImportError("openpyxl is required for .xlsx/.xls files")

        wb = None
        try:
            wb = self._load_workbook(self.file_path, data_only=True)
            meta["sheet_count"] = len(wb.sheetnames)

            # Collect per-sheet data first, then render text
            per_sheet: List[Dict[str, Any]] = []  # [{name, row_items, image_items}]
            any_openpyxl_images = False

            for _, sheet_name in enumerate(wb.sheetnames):
                ws = wb[sheet_name]

                # Rows and table
                row_items: List[Dict[str, Any]] = []
                table: List[List[str]] = []
                row_count = 0
                col_count = 0
                headers = []

                for r_idx, row in enumerate(ws.iter_rows(values_only=False), start=1):
                    row_data = []
                    for c_idx, cell in enumerate(row, start=1):
                        cell_value = str(cell.value) if cell.value is not None else ""
                        # Extract hyperlink if present
                        hyperlink = getattr(cell, 'hyperlink', None)
                        if hyperlink and hyperlink.target:
                            cell_value += f" [Link: {hyperlink.target}]"
                        row_data.append(cell_value)
                    
                    if any(cell.strip() for cell in row_data):
                        if r_idx == 1:
                            headers = row_data  # First row as headers
                        else:
                            # Structure as "Header: Value"
                            paired = [f"{headers[i] if i < len(headers) else f'Col{i+1}'}: {cell}" for i, cell in enumerate(row_data)]
                            row_items.append({"type": "row", "y": r_idx, "cells": paired})
                        table.append(row_data)
                        row_count += 1
                        col_count = max(col_count, len(row_data))

                tables.append({"sheet": sheet_name, "content": table})
                meta["row_counts"].append(row_count)
                meta["column_counts"].append(col_count)

                # Helper to get image top-left row (fallback to 1)
                def _image_row_from_anchor(img_obj: Any) -> int:
                    try:
                        from openpyxl.drawing.spreadsheet_drawing import OneCellAnchor, TwoCellAnchor  # pylint: disable=import-outside-toplevel,import-error
                        from openpyxl.utils.cell import coordinate_to_tuple  # pylint: disable=import-outside-toplevel,import-error
                        anchor = getattr(img_obj, "anchor", None)
                        if isinstance(anchor, (OneCellAnchor, TwoCellAnchor)) and hasattr(anchor, "_from"):
                            return int(getattr(anchor._from, "row", 0)) + 1  # zero- to one-based  # pylint: disable=protected-access
                        if isinstance(anchor, str):
                            r, _ = coordinate_to_tuple(anchor)
                            return int(r)
                    except (ImportError, AttributeError):
                        pass
                    return 1

                # Images via openpyxl
                image_items: List[Dict[str, Any]] = []
                try:
                    images_in_sheet = getattr(ws, "_images", getattr(ws, "images", []))
                    for img in images_in_sheet:
                        try:
                            if hasattr(img, "_data"):
                                img_data = img._data() if callable(img._data) else img._data  # pylint: disable=protected-access
                                img_format = getattr(img, "format", "png")
                            elif hasattr(img, "ref") and hasattr(wb, "_archive"):
                                img_data = wb._archive.read(img.ref)  # pylint: disable=protected-access
                                img_format = getattr(img, "format", "png")
                            else:
                                continue
                            uid = self._extract_image(img_data, img_format, sheet_name, images)
                            img_row = _image_row_from_anchor(img)
                            image_items.append({"type": "image", "y": float(img_row) + 0.1, "uid": uid})
                            any_openpyxl_images = True
                        except (AttributeError, OSError):
                            continue
                except (AttributeError, OSError):
                    pass

                per_sheet.append({"name": sheet_name, "row_items": row_items, "image_items": image_items})

            # Single fallback to archive if no images were discovered at all
            if not any_openpyxl_images:
                try:
                    with zipfile.ZipFile(self.file_path) as archive:
                        media = [n for n in archive.namelist() if n.startswith("xl/media/")]
                        if media and per_sheet:
                            target = per_sheet[0]
                            max_row_y = max((ri["y"] for ri in target["row_items"]), default=0)
                            for idx, item in enumerate(media):
                                try:
                                    img_data = archive.read(item)
                                    ext = item.split(".")[-1] if "." in item else "bin"
                                    uid = self._extract_image(img_data, ext, target["name"], images)
                                    target["image_items"].append(
                                        {"type": "image", "y": float(max_row_y) + 1.0 + idx * 0.1, "uid": uid}
                                    )
                                except (KeyError, OSError):
                                    continue
                except (OSError, zipfile.BadZipFile):
                    pass

            # Render text per sheet with header-value pairs
            for i, sheet_data in enumerate(per_sheet, start=1):
                row_items = sheet_data["row_items"]
                image_items = sheet_data["image_items"]

                all_items = row_items + image_items
                all_items.sort(key=lambda x: x["y"])

                lines: List[str] = []
                for item in all_items:
                    if item["type"] == "row":
                        lines.append(" | ".join(item["cells"]).rstrip())
                    else:
                        lines.append(f"![{item['uid']}]")

                text_by_sheet[f"sheet_{i}"] = "\n".join(lines).strip()

            meta["image_count"] = len(images)
            meta["table_count"] = len(tables)

            # return the extracted text, images, tables, and metadata
            return text_by_sheet, images, tables, meta
        except (OSError, ValueError, ImportError) as _:
            raise
        finally:
            if wb is not None:
                try:
                    wb.close()
                except (AttributeError, OSError):
                    pass
 
 
# Backwards-compatible alias for callers using the old method name
Excel.extractContent = Excel.extract_content
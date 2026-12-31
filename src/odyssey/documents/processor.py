"""Multi-format document text extraction and ciphered document creation."""

from __future__ import annotations

import importlib
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from odyssey.constants import (
    MAX_CONTENT_SCAN_BYTES,
    OPENDOC_EXTENSIONS,
    TEXT_EXTENSIONS,
    VIRUS_SIGNATURE,
)
from odyssey.logging_utils import utc_now_iso


def _optional_import(module_name: str) -> Any | None:
    try:
        return importlib.import_module(module_name)
    except ImportError:
        return None


_DOCX = _optional_import("docx")
_PYPDF = _optional_import("pypdf")
_OPENPYXL = _optional_import("openpyxl")
_PPTX = _optional_import("pptx")

_RTF_DEST_KEYWORDS: frozenset[str] = frozenset(
    {
        "fonttbl",
        "colortbl",
        "stylesheet",
        "info",
        "pict",
        "header",
        "headerl",
        "headerr",
        "headerf",
        "footer",
        "footerl",
        "footerr",
        "footerf",
        "listtable",
        "listoverridetable",
        "generator",
    }
)
_RTF_DEST_HEAD_RE = re.compile(r"\\(?:\*\\([a-zA-Z]+)|([a-zA-Z]+))")
_RTF_PAR_RE = re.compile(r"\\(?:par|line)(?![a-zA-Z]) ?")
_RTF_TAB_RE = re.compile(r"\\tab(?![a-zA-Z]) ?")
_RTF_HEX_RE = re.compile(r"\\'([0-9a-fA-F]{2})")
_RTF_CTRL_RE = re.compile(r"\\[a-zA-Z]+-?\d* ?|[{}]")


def _strip_rtf_destinations(raw: str) -> str:
    """Remove ignorable {\\*\\...} and metadata RTF groups with nested braces."""
    out: list[str] = []
    idx = 0
    length = len(raw)
    while idx < length:
        ch = raw[idx]
        if ch == "\\" and idx + 1 < length:
            out.append(raw[idx : idx + 2])
            idx += 2
            continue
        if ch == "{":
            head = raw[idx + 1 : idx + 40].lstrip()
            match = _RTF_DEST_HEAD_RE.match(head)
            is_ignorable = head.startswith("\\*")
            kw = (match.group(1) or match.group(2) or "").lower() if match else ""
            if is_ignorable or kw in _RTF_DEST_KEYWORDS:
                depth = 1
                idx += 1
                while idx < length and depth > 0:
                    if raw[idx] == "\\" and idx + 1 < length:
                        idx += 2
                        continue
                    if raw[idx] == "{":
                        depth += 1
                    elif raw[idx] == "}":
                        depth -= 1
                    idx += 1
                continue
        out.append(ch)
        idx += 1
    return "".join(out)


def _strip_rtf(raw: str) -> str:
    """Extract readable text from basic RTF markup without third-party dependencies."""
    text = _strip_rtf_destinations(raw)
    text = (
        text.replace(r"\\", "\x00BS\x00").replace(r"\{", "\x00LB\x00").replace(r"\}", "\x00RB\x00")
    )
    text = _RTF_PAR_RE.sub("\n", text)
    text = _RTF_TAB_RE.sub("\t", text)
    text = _RTF_HEX_RE.sub(lambda m: chr(int(m.group(1), 16)), text)
    text = _RTF_CTRL_RE.sub("", text)
    text = text.replace("\x00BS\x00", "\\").replace("\x00LB\x00", "{").replace("\x00RB\x00", "}")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


@dataclass(frozen=True)
class DocumentCapabilities:
    """Availability matrix for document format processors."""

    docx: bool
    pdf: bool
    xlsx: bool
    pptx: bool
    opendocument: bool = True
    rtf: bool = True

    def to_dict(self) -> dict[str, bool]:
        return {
            "text": True,
            "rtf": self.rtf,
            "opendocument": self.opendocument,
            "docx": self.docx,
            "pdf": self.pdf,
            "xlsx": self.xlsx,
            "pptx": self.pptx,
        }


def get_document_capabilities() -> DocumentCapabilities:
    """Return currently available document format capabilities."""
    return DocumentCapabilities(
        docx=_DOCX is not None,
        pdf=_PYPDF is not None,
        xlsx=_OPENPYXL is not None,
        pptx=_PPTX is not None,
        opendocument=True,
        rtf=True,
    )


class DocumentProcessor:
    """Cross-platform text extractor and encrypted document writer."""

    def __init__(self, signature: str = VIRUS_SIGNATURE) -> None:
        self._signature = signature
        self.capabilities = get_document_capabilities()

    def extract_text(self, file_path: Path) -> tuple[str | None, str | None]:
        """Extract UTF-8 text from supported documents, OpenDocument, RTF, or text files."""
        ext = file_path.suffix.lower()
        if ext == ".rtf":
            try:
                raw = file_path.read_text(encoding="utf-8", errors="replace")
                return _strip_rtf(raw), None
            except OSError as exc:
                return None, f"Error reading RTF file: {exc}"
        if ext in TEXT_EXTENSIONS:
            try:
                return file_path.read_text(encoding="utf-8", errors="replace"), None
            except OSError as exc:
                return None, f"Error reading text file: {exc}"
        if ext in OPENDOC_EXTENSIONS:
            return self._extract_opendocument(file_path)
        if ext == ".docx":
            return self._extract_docx(file_path)
        if ext == ".pdf":
            return self._extract_pdf(file_path)
        if ext == ".xlsx":
            return self._extract_xlsx(file_path)
        if ext == ".pptx":
            return self._extract_pptx(file_path)
        return None, f"Unsupported file type: {ext}"

    def _extract_opendocument(self, file_path: Path) -> tuple[str | None, str | None]:
        """Extract text from .odt/.ods/.odp archives using stdlib zipfile + XML."""
        try:
            with zipfile.ZipFile(file_path, "r") as archive:
                if "content.xml" not in archive.namelist():
                    return None, "Invalid OpenDocument archive (missing content.xml)"
                info = archive.getinfo("content.xml")
                if info.file_size > MAX_CONTENT_SCAN_BYTES:
                    return None, f"OpenDocument content.xml exceeds size cap ({info.file_size} B)"
                with archive.open(info, "r") as stream:
                    xml_bytes = stream.read(MAX_CONTENT_SCAN_BYTES + 1)
                if len(xml_bytes) > MAX_CONTENT_SCAN_BYTES:
                    return None, "OpenDocument content.xml decompressed stream exceeds size cap"
            root = ET.fromstring(xml_bytes)  # noqa: S314
            chunks = [seg.strip() for seg in root.itertext() if seg and seg.strip()]
            return "\n".join(chunks), None
        except Exception as exc:
            return None, f"Error reading OpenDocument ({file_path.suffix}): {exc}"

    @staticmethod
    def _check_zip_uncompressed_cap(file_path: Path, label: str) -> str | None:
        max_total = MAX_CONTENT_SCAN_BYTES * 4
        try:
            with zipfile.ZipFile(file_path, "r") as archive:
                total = sum(info.file_size for info in archive.infolist())
                if total > max_total:
                    return f"{label} uncompressed archive exceeds size cap ({total} B)"
        except zipfile.BadZipFile:
            return None  # Let format parser report the specific error cleanly
        except OSError as exc:
            return f"Error reading {label}: {exc}"
        return None

    def _extract_docx(self, file_path: Path) -> tuple[str | None, str | None]:
        if _DOCX is None:
            return None, "python-docx not installed"
        cap_err = self._check_zip_uncompressed_cap(file_path, "DOCX")
        if cap_err is not None:
            return None, cap_err
        try:
            doc = _DOCX.Document(str(file_path))
            lines: list[str] = []
            budget = MAX_CONTENT_SCAN_BYTES
            for p in doc.paragraphs:
                if p.text.strip():
                    lines.append(p.text)
                    budget -= len(p.text) + 1
                    if budget <= 0:
                        break
            if budget > 0:
                for table in doc.tables:
                    for row in table.rows:
                        cells = [c.text.strip() for c in row.cells if c.text.strip()]
                        if cells:
                            line = " | ".join(cells)
                            lines.append(line)
                            budget -= len(line) + 1
                            if budget <= 0:
                                break
                    if budget <= 0:
                        break
            return "\n".join(lines), None
        except Exception as exc:
            return None, f"Error reading DOCX: {exc}"

    def _extract_pdf(self, file_path: Path) -> tuple[str | None, str | None]:
        if _PYPDF is None:
            return None, "pypdf not installed"
        try:
            reader = _PYPDF.PdfReader(str(file_path))
            pages: list[str] = []
            budget = MAX_CONTENT_SCAN_BYTES
            for page in reader.pages:
                text = page.extract_text() or ""
                if text.strip():
                    pages.append(text[:budget])
                    budget -= len(text) + 1
                    if budget <= 0:
                        break
            return "\n".join(pages), None
        except Exception as exc:
            return None, f"Error reading PDF: {exc}"

    def _extract_xlsx(self, file_path: Path) -> tuple[str | None, str | None]:
        if _OPENPYXL is None:
            return None, "openpyxl not installed"
        workbook: Any = None
        try:
            workbook = _OPENPYXL.load_workbook(str(file_path), data_only=True, read_only=True)
            lines: list[str] = []
            char_budget = MAX_CONTENT_SCAN_BYTES
            for sheet_name in workbook.sheetnames:
                if char_budget <= 0:
                    break
                sheet = workbook[sheet_name]
                header = f"=== Sheet: {sheet_name} ==="
                lines.append(header)
                char_budget -= len(header) + 1
                for row in sheet.iter_rows(values_only=True):
                    vals = [str(cell) for cell in row if cell is not None]
                    if vals:
                        row_line = " | ".join(vals)
                        lines.append(row_line)
                        char_budget -= len(row_line) + 1
                        if char_budget <= 0:
                            break
            return "\n".join(lines), None
        except Exception as exc:
            return None, f"Error reading XLSX: {exc}"
        finally:
            if workbook is not None:
                workbook.close()

    @classmethod
    def _collect_pptx_shape_text(cls, shape: Any, lines: list[str], budget: list[int]) -> None:
        if budget[0] <= 0:
            return
        text = getattr(shape, "text", "")
        if isinstance(text, str) and text.strip():
            lines.append(text)
            budget[0] -= len(text) + 1
        if budget[0] > 0 and getattr(shape, "has_table", False):
            table = getattr(shape, "table", None)
            if table is not None:
                for row in table.rows:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        line = " | ".join(cells)
                        lines.append(line)
                        budget[0] -= len(line) + 1
                        if budget[0] <= 0:
                            return
        child_shapes = getattr(shape, "shapes", None)
        if child_shapes is not None:
            for child in child_shapes:
                cls._collect_pptx_shape_text(child, lines, budget)

    def _extract_pptx(self, file_path: Path) -> tuple[str | None, str | None]:
        if _PPTX is None:
            return None, "python-pptx not installed"
        cap_err = self._check_zip_uncompressed_cap(file_path, "PPTX")
        if cap_err is not None:
            return None, cap_err
        try:
            prs = _PPTX.Presentation(str(file_path))
            lines: list[str] = []
            budget = [MAX_CONTENT_SCAN_BYTES]
            for idx, slide in enumerate(prs.slides, 1):
                if budget[0] <= 0:
                    break
                lines.append(f"=== Slide {idx} ===")
                for shape in slide.shapes:
                    self._collect_pptx_shape_text(shape, lines, budget)
            return "\n".join(lines), None
        except Exception as exc:
            return None, f"Error reading PPTX: {exc}"

    def write_encrypted_docx(
        self,
        *,
        original_name: str,
        encrypted_text: str,
        algorithm: str,
        output_path: Path,
        cipher_metadata: dict[str, Any] | None = None,
    ) -> tuple[bool, str | None]:
        """Write ciphered content into a structured educational Word document."""
        if _DOCX is None:
            return False, "python-docx not installed"
        try:
            doc = _DOCX.Document()
            doc.add_heading(f"Encrypted Document - {algorithm.upper()}", 0)
            doc.add_paragraph(f"<!-- {self._signature} -->")
            doc.add_paragraph(f"<!-- Encryption: {algorithm.upper()} -->")
            if cipher_metadata is not None:
                meta_json = json.dumps(cipher_metadata, sort_keys=True)
                doc.add_paragraph(f"<!-- Cipher-Metadata: {meta_json} -->")
            doc.add_paragraph(f"<!-- Original: {original_name} -->")
            doc.add_paragraph(f"<!-- Timestamp: {utc_now_iso()} -->")
            doc.add_heading("Encrypted Content:", level=1)
            for line in encrypted_text.splitlines():
                doc.add_paragraph(line)
            doc.add_heading("Educational Note:", level=1)
            doc.add_paragraph(
                f"This document was encrypted with {algorithm.upper()} for educational analysis."
            )
            doc.save(str(output_path))
            return True, None
        except Exception as exc:
            return False, f"Error writing encrypted DOCX: {exc}"

    def write_recovered_docx(
        self,
        *,
        source_name: str,
        decrypted_text: str,
        output_path: Path,
    ) -> tuple[bool, str | None]:
        """Write recovered plaintext back into a clean Word document."""
        if _DOCX is None:
            return False, "python-docx not installed"
        try:
            doc = _DOCX.Document()
            doc.add_heading("Recovered Document", 0)
            for line in decrypted_text.splitlines():
                doc.add_paragraph(line)
            doc.add_paragraph("")
            doc.add_paragraph(f"Recovered from: {source_name} at {utc_now_iso()}")
            doc.save(str(output_path))
            return True, None
        except Exception as exc:
            return False, f"Error writing recovered DOCX: {exc}"

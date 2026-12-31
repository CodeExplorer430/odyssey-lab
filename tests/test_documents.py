"""Tests for multi-format DocumentProcessor."""

from __future__ import annotations

from pathlib import Path

import pytest

from odyssey.documents import DocumentProcessor, get_document_capabilities


def test_extract_plain_text_and_unsupported_extension(tmp_path: Path) -> None:
    processor = DocumentProcessor()
    txt = tmp_path / "sample.txt"
    txt.write_text("Hello Odyssey", encoding="utf-8")

    text, err = processor.extract_text(txt)
    assert err is None
    assert text == "Hello Odyssey"

    unknown = tmp_path / "archive.zip"
    unknown.write_bytes(b"PK\x03\x04")
    text2, err2 = processor.extract_text(unknown)
    assert text2 is None
    assert err2 is not None and "Unsupported" in err2


def test_docx_write_and_extract_when_installed(tmp_path: Path) -> None:
    caps = get_document_capabilities()
    if not caps.docx:
        pytest.skip("python-docx optional extra not installed")

    processor = DocumentProcessor()
    out_docx = tmp_path / "sample_ODYSSEY_ENCRYPTED.docx"
    ok, err = processor.write_encrypted_docx(
        original_name="sample.docx",
        encrypted_text="Uryyb Bqlffrl",
        algorithm="rot13",
        output_path=out_docx,
    )
    assert ok is True
    assert err is None

    extracted, extract_err = processor.extract_text(out_docx)
    assert extract_err is None
    assert extracted is not None
    assert "Uryyb Bqlffrl" in extracted


def test_xlsx_pptx_and_pdf_extract_when_installed(tmp_path: Path) -> None:
    caps = get_document_capabilities()
    processor = DocumentProcessor()

    if caps.xlsx:
        import importlib

        openpyxl = importlib.import_module("openpyxl")

        wb = openpyxl.Workbook()
        ws = wb.active
        assert ws is not None
        ws.title = "LabSheet"
        ws.append(["Cipher", "Status"])
        ws.append(["Vigenere", "Verified"])
        xlsx_path = tmp_path / "grades.xlsx"
        wb.save(str(xlsx_path))
        wb.close()

        text, err = processor.extract_text(xlsx_path)
        assert err is None and text is not None
        assert "LabSheet" in text and "Vigenere" in text

    if caps.pptx:
        from pptx import Presentation

        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[5])
        textbox = slide.shapes.add_textbox(100, 100, 500, 100)
        textbox.text_frame.text = "Odyssey Presentation Slide"
        pptx_path = tmp_path / "deck.pptx"
        prs.save(str(pptx_path))

        text, err = processor.extract_text(pptx_path)
        assert err is None and text is not None
        assert "Odyssey Presentation Slide" in text

    if caps.pdf:
        from pypdf import PdfWriter

        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        pdf_path = tmp_path / "blank.pdf"
        with pdf_path.open("wb") as handle:
            writer.write(handle)

        text, err = processor.extract_text(pdf_path)
        assert err is None and text is not None


def test_opendocument_rtf_and_structured_text_formats(tmp_path: Path) -> None:
    import zipfile

    processor = DocumentProcessor()

    # Built-in OpenDocument (.odt, .ods, .odp) via stdlib zipfile + XML
    for ext, xml_body in (
        (".odt", "<office:body><text:p>Odyssey ODT Essay</text:p></office:body>"),
        (
            ".ods",
            "<office:body><table:table-cell>Odyssey ODS Cell</table:table-cell></office:body>",
        ),
        (".odp", "<office:body><draw:text-box>Odyssey ODP Slide</draw:text-box></office:body>"),
    ):
        od_path = tmp_path / f"sample{ext}"
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<office:document-content "
            'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
            'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
            'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
            'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0">'
            f"{xml_body}</office:document-content>"
        )
        with zipfile.ZipFile(od_path, "w") as zf:
            zf.writestr("content.xml", xml)

        text, err = processor.extract_text(od_path)
        assert err is None and text is not None
        assert ext.lstrip(".").upper() in text

    # RTF extraction (preserves \pard without turning it into 'd' and strips fonttbl)
    rtf_path = tmp_path / "notes.rtf"
    rtf_path.write_text(
        r"{\rtf1\ansi{\fonttbl\f0 Arial;}\pard Hello \b Odyssey\b0 \par Second line}",
        encoding="utf-8",
    )
    rtf_text, rtf_err = processor.extract_text(rtf_path)
    assert rtf_err is None and rtf_text is not None
    assert "Hello Odyssey" in rtf_text and "Second line" in rtf_text
    assert "Arial" not in rtf_text
    assert not rtf_text.startswith("d ")

    # Structured config & code formats (.yaml, .xml, .toml, .sql)
    for name, body in (
        ("config.yaml", "project: odyssey-lab\n"),
        ("schema.xml", "<root><item>Odyssey</item></root>\n"),
        ("query.sql", "SELECT * FROM findings;\n"),
    ):
        fpath = tmp_path / name
        fpath.write_text(body, encoding="utf-8")
        out, err = processor.extract_text(fpath)
        assert err is None and out == body


def test_opendocument_oversized_xml_is_rejected(tmp_path: Path, monkeypatch: object) -> None:
    import zipfile

    import pytest

    import odyssey.documents.processor as proc_mod

    assert isinstance(monkeypatch, pytest.MonkeyPatch)
    monkeypatch.setattr(proc_mod, "MAX_CONTENT_SCAN_BYTES", 64)
    od_path = tmp_path / "bomb.odt"
    with zipfile.ZipFile(od_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.xml", "<doc>" + ("A" * 512) + "</doc>")

    text, err = DocumentProcessor().extract_text(od_path)
    assert text is None
    assert err is not None and "size cap" in err


def test_rtf_nested_destinations_and_docx_metadata_recovery(tmp_path: Path) -> None:
    processor = DocumentProcessor()

    # Nested RTF fonttbl & ignorable {\*\stylesheet ...} groups must be stripped cleanly
    rtf_path = tmp_path / "nested.rtf"
    rtf_path.write_text(
        r"{\rtf1\ansi{\fonttbl{\f0\fnil Arial;}{\f1 Times;}}"
        r"{\*\stylesheet{\s0 Normal;}}\pard Keep \{braces\} \par Line Two}",
        encoding="utf-8",
    )
    text, err = processor.extract_text(rtf_path)
    assert err is None and text is not None
    assert "Arial" not in text and "Normal" not in text
    assert "Keep {braces}" in text and "Line Two" in text

    if get_document_capabilities().docx:
        enc_docx = tmp_path / "vig_ODYSSEY_ENCRYPTED.docx"
        ok, w_err = processor.write_encrypted_docx(
            original_name="vig.docx",
            encrypted_text="Sample ciphertext",
            algorithm="vigenere",
            output_path=enc_docx,
            cipher_metadata={"algorithm": "vigenere", "key": "ODYSSEY"},
        )
        assert ok is True and w_err is None
        extracted, e_err = processor.extract_text(enc_docx)
        assert e_err is None and extracted is not None
        assert "Cipher-Metadata:" in extracted and "ODYSSEY" in extracted

        rec_docx = tmp_path / "vig_RECOVERED.docx"
        ok2, w_err2 = processor.write_recovered_docx(
            source_name=enc_docx.name, decrypted_text="Recovered plaintext", output_path=rec_docx
        )
        assert ok2 is True and w_err2 is None
        rec_text, r_err = processor.extract_text(rec_docx)
        assert r_err is None and rec_text is not None and "Recovered plaintext" in rec_text

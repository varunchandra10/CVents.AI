"""
test_armor.py — CVents.AI
Unit and Contract Tests for File Ingestion Armor (Pre-Flight Guardrail Layer).
Verifies Acceptance Gate 2.1:
- A PDF containing '<</JavaScript "alert(1)">>' is rejected with 'active_content_detected'.
- A .pdf file renamed from a .zip archive is rejected with 'magic_byte_mismatch'.
- Uploading a file with a path like '../../system/passwords.txt' raises PathTraversalError.
- Uploading the same SHA-256 file twice returns 'DUPLICATE_DETECTED' without re-processing.
- Embedded VBA macros and dangerous extensions (.docm, etc.) are rejected.
- Valid clean PDFs and DOCX files pass successfully.
"""

import io
from pathlib import Path
import tempfile
from typing import Generator
import zipfile
import pytest

from backend.core.exceptions import PathTraversalError
from backend.ingestion.armor import ArmorDecision, FileIngestionArmor


@pytest.fixture
def armor() -> FileIngestionArmor:
    return FileIngestionArmor()


@pytest.fixture
def temp_dir() -> Generator[Path, None, None]:
    """Provides a temporary directory inside the workspace for test files."""
    test_dir = Path(__file__).resolve().parent / "_test_armor_tmp"
    test_dir.mkdir(parents=True, exist_ok=True)
    yield test_dir
    # Cleanup files
    for item in test_dir.glob("*"):
        try:
            item.unlink()
        except OSError:
            pass
    try:
        test_dir.rmdir()
    except OSError:
        pass


# ==============================================================================
# 1. Active Content (PDF JavaScript) Rejection
# ==============================================================================

def test_pdf_javascript_rejected(armor: FileIngestionArmor, temp_dir: Path) -> None:
    """
    Acceptance Gate 2.1:
    A PDF containing '<</JavaScript "alert(1)">>' is rejected with 'active_content_detected'.
    """
    hostile_pdf = temp_dir / "malicious_script.pdf"
    # Create valid PDF structure embedding JavaScript action
    hostile_content = (
        b"%PDF-1.7\n"
        b"1 0 obj\n"
        b"<< /Type /Catalog /Pages 2 0 R /OpenAction 3 0 R >>\n"
        b"endobj\n"
        b"2 0 obj\n"
        b"<< /Type /Pages /Kids [] /Count 0 >>\n"
        b"endobj\n"
        b"3 0 obj\n"
        b"<< /Type /Action /S /JavaScript /JS (app.alert('pwned');) >>\n"
        b"endobj\n"
        b"xref\n0 4\n0000000000 65535 f \n"
        b"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n180\n%%EOF"
    )
    hostile_pdf.write_bytes(hostile_content)

    result = armor.check(hostile_pdf)
    assert result.decision == ArmorDecision.REJECTED
    assert result.rejection_reason == "active_content_detected"
    assert result.is_safe is False


# ==============================================================================
# 2. Magic Byte Masquerade Rejection
# ==============================================================================

def test_zip_renamed_to_pdf_rejected(armor: FileIngestionArmor, temp_dir: Path) -> None:
    """
    Acceptance Gate 2.1:
    A .pdf file renamed from a .zip archive is rejected with 'magic_byte_mismatch'.
    """
    fake_pdf = temp_dir / "archive_disguised.pdf"
    # Create a real zip archive and write it to .pdf
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w") as zf:
        zf.writestr("secret.exe", b"fake binary payload")
    fake_pdf.write_bytes(zip_buffer.getvalue())

    result = armor.check(fake_pdf)
    assert result.decision == ArmorDecision.REJECTED
    assert result.rejection_reason == "magic_byte_mismatch"
    assert "ZIP" in result.details.get("reason", "")
    assert result.is_safe is False


# ==============================================================================
# 3. Path Traversal Guard
# ==============================================================================

def test_path_traversal_raises_error(armor: FileIngestionArmor, temp_dir: Path) -> None:
    """
    Acceptance Gate 2.1:
    Uploading a file with a path like '../../system/passwords.txt' raises PathTraversalError.
    """
    traversal_path = "../../system/passwords.txt"

    with pytest.raises(PathTraversalError):
        armor.check(traversal_path)

    # Also test path traversal in declared_filename
    dummy_file = temp_dir / "safe.pdf"
    dummy_file.write_bytes(b"%PDF-1.5\n%%EOF")

    with pytest.raises(PathTraversalError):
        armor.check(dummy_file, declared_filename="../../etc/shadow.pdf")

    # Also test escape from allowed_base_dir
    with pytest.raises(PathTraversalError):
        armor.check(dummy_file, allowed_base_dir=temp_dir / "isolated_subdir")


# ==============================================================================
# 4. SHA-256 Fingerprint & Duplicate Detection
# ==============================================================================

def test_duplicate_sha256_detection(armor: FileIngestionArmor, temp_dir: Path) -> None:
    """
    Acceptance Gate 2.1:
    Uploading the same SHA-256 file twice returns 'DUPLICATE_DETECTED' without re-processing.
    """
    clean_doc = temp_dir / "resume_original.pdf"
    clean_doc.write_bytes(b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\nxref\n0 3\n0000000000 65535 f \ntrailer\n<< /Size 3 /Root 1 0 R >>\nstartxref\n110\n%%EOF")

    # First check: passes
    first_result = armor.check(clean_doc)
    assert first_result.decision == ArmorDecision.PASSED
    sha256 = first_result.sha256_hash
    assert len(sha256) == 64

    # Second check with simulated database existing_hashes
    existing_hashes = {sha256}
    second_result = armor.check(clean_doc, existing_hashes=existing_hashes)
    assert second_result.decision == ArmorDecision.DUPLICATE_DETECTED
    assert second_result.rejection_reason == "duplicate_detected"
    assert second_result.sha256_hash == sha256


# ==============================================================================
# 5. Dangerous Macro & Extension Rejection
# ==============================================================================

def test_macro_enabled_extensions_rejected(armor: FileIngestionArmor, temp_dir: Path) -> None:
    """Verifies that .docm, .xlsm, .pptm, .exe extensions are rejected outright."""
    for ext in [".docm", ".xlsm", ".pptm", ".exe", ".bat"]:
        file_path = temp_dir / f"dangerous_file{ext}"
        file_path.write_bytes(b"dummy payload")
        result = armor.check(file_path)
        assert result.decision == ArmorDecision.REJECTED
        assert result.rejection_reason == "forbidden_macro_extension"


def test_docx_embedded_macro_rejected(armor: FileIngestionArmor, temp_dir: Path) -> None:
    """Verifies that a .docx file hiding a vbaProject.bin macro file is rejected."""
    infected_docx = temp_dir / "resume_with_macro.docx"
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("[Content_Types].xml", b"<Types></Types>")
        zf.writestr("word/vbaProject.bin", b"evil macro byte stream")
    infected_docx.write_bytes(zip_buf.getvalue())

    result = armor.check(infected_docx)
    assert result.decision == ArmorDecision.REJECTED
    assert result.rejection_reason == "macro_detected"


# ==============================================================================
# 6. Clean Document Verification
# ==============================================================================

def test_clean_pdf_and_docx_pass(armor: FileIngestionArmor, temp_dir: Path) -> None:
    """Verifies that legitimate, clean PDF and DOCX files pass all armor stages."""
    # Clean PDF
    clean_pdf = temp_dir / "valid_resume.pdf"
    clean_pdf.write_bytes(b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\nxref\n0 3\n0000000000 65535 f \ntrailer\n<< /Size 3 /Root 1 0 R >>\nstartxref\n110\n%%EOF")

    pdf_result = armor.check(clean_pdf)
    assert pdf_result.decision == ArmorDecision.PASSED
    assert pdf_result.is_safe is True
    assert pdf_result.file_type == ".pdf"

    # Clean DOCX
    clean_docx = temp_dir / "valid_resume.docx"
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("[Content_Types].xml", b"<Types></Types>")
        zf.writestr("word/document.xml", b"<document>Hello Resume</document>")
    clean_docx.write_bytes(zip_buf.getvalue())

    docx_result = armor.check(clean_docx)
    assert docx_result.decision == ArmorDecision.PASSED
    assert docx_result.is_safe is True
    assert docx_result.file_type == ".docx"

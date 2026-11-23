"""
magic_bytes.py — CVents.AI
File Header Magic Byte Signatures and File Type Validation.
Prevents file masquerading (e.g., zip files disguised as .pdf).
"""

from pathlib import Path
from typing import Dict, List, Tuple

# Canonical Magic Byte Signatures
MAGIC_BYTE_SIGNATURES: Dict[str, List[bytes]] = {
    ".pdf": [b"%PDF-"],
    ".docx": [b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"],
    ".doc": [b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"],
    ".png": [b"\x89PNG\r\n\x1a\n"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
}

# Forbidden macro-enabled or executable extensions rejected outright
FORBIDDEN_MACRO_EXTENSIONS = frozenset({
    ".docm",
    ".xlsm",
    ".pptm",
    ".dotm",
    ".xltm",
    ".ppam",
    ".ppsm",
    ".vba",
    ".exe",
    ".bat",
    ".cmd",
    ".ps1",
    ".vbs",
    ".sh",
    ".msi",
    ".scr",
    ".jar",
})

SUPPORTED_EXTENSIONS = frozenset({
    ".pdf",
    ".docx",
    ".txt",
    ".md",
    ".markdown",
    ".png",
    ".jpg",
    ".jpeg",
})


def check_magic_bytes(header_bytes: bytes, declared_ext: str) -> Tuple[bool, str]:
    """
    Validates that the file header matches its declared extension.
    Returns (is_valid, reason).
    """
    ext = declared_ext.lower()
    if not ext.startswith("."):
        ext = f".{ext}"

    # Reject forbidden macro/executable extensions outright
    if ext in FORBIDDEN_MACRO_EXTENSIONS:
        return False, "forbidden_macro_extension"

    # PDF validation
    if ext == ".pdf":
        if header_bytes.startswith(b"PK"):
            return False, "magic_byte_mismatch: declared .pdf but contains ZIP archive header"
        if not header_bytes.startswith(b"%PDF-"):
            return False, "magic_byte_mismatch: declared .pdf but missing %PDF- header"
        return True, "ok"

    # DOCX validation (must be a ZIP container)
    if ext == ".docx":
        if not any(header_bytes.startswith(sig) for sig in MAGIC_BYTE_SIGNATURES[".docx"]):
            return False, "magic_byte_mismatch: declared .docx but missing ZIP container signature"
        return True, "ok"

    # Images
    if ext in (".png", ".jpg", ".jpeg"):
        expected_sigs = MAGIC_BYTE_SIGNATURES.get(ext, [])
        if not any(header_bytes.startswith(sig) for sig in expected_sigs):
            return False, f"magic_byte_mismatch: declared {ext} but header does not match signature"
        return True, "ok"

    # Text / Markdown files
    if ext in (".txt", ".md", ".markdown"):
        # Binary null bytes indicate binary files disguised as text
        if b"\x00" in header_bytes[:1024]:
            return False, "magic_byte_mismatch: declared text file contains binary null bytes"
        return True, "ok"

    return False, f"unsupported_extension: {ext}"

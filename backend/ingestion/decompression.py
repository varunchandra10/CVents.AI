"""
decompression.py — CVents.AI
Decompression Bomb and Nested Archive Guard.
Protects against zip bombs, recursive archives, and macro-infected Office documents.
"""

from pathlib import Path
from typing import Any, Dict, Tuple
import zipfile

from backend.core.logging import get_logger

logger = get_logger("cvents.ingestion.decompression")

# Safety limits
MAX_TOTAL_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB max uncompressed size
MAX_COMPRESSION_RATIO = 100.0                     # Max uncompressed / compressed ratio
MAX_FILE_COUNT = 1500                             # Max files allowed in archive


class DecompressionBombGuard:
    """
    Inspects ZIP-based containers (such as DOCX) to detect decompression bombs,
    excessive compression ratios, nested archives, and embedded VBA macros.
    """

    @staticmethod
    def inspect_zip(file_path: Path) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Inspects an archive before decompression.
        Returns (is_safe, rejection_reason, details).
        """
        if not zipfile.is_zipfile(file_path):
            return False, "invalid_zip_container", {}

        total_uncompressed = 0
        total_compressed = 0
        file_count = 0
        has_content_types = False

        try:
            with zipfile.ZipFile(file_path, "r") as zf:
                infolist = zf.infolist()
                file_count = len(infolist)

                if file_count > MAX_FILE_COUNT:
                    return False, "decompression_bomb_detected", {
                        "reason": f"File count {file_count} exceeds maximum {MAX_FILE_COUNT}"
                    }

                for info in infolist:
                    filename_lower = info.filename.lower()

                    # 1. Macro Detection (vbaProject.bin in docx)
                    if "vbaproject.bin" in filename_lower or filename_lower.startswith("word/vba"):
                        return False, "macro_detected", {
                            "entry": info.filename,
                            "reason": "Embedded VBA macro detected in document container"
                        }

                    # 2. Nested Archive Guard
                    if any(filename_lower.endswith(ext) for ext in (".zip", ".tar", ".gz", ".7z", ".rar")):
                        return False, "nested_archive_detected", {
                            "entry": info.filename,
                            "reason": "Nested archive rejected to prevent recursive bomb"
                        }

                    # 3. Path Traversal within Zip Entries
                    if ".." in info.filename or info.filename.startswith(("/", "\\")):
                        return False, "zip_path_traversal_detected", {
                            "entry": info.filename,
                            "reason": "Zip entry contains traversal path"
                        }

                    if info.filename == "[Content_Types].xml":
                        has_content_types = True

                    total_uncompressed += info.file_size
                    total_compressed += info.compress_size

            # Check uncompressed size limit
            if total_uncompressed > MAX_TOTAL_UNCOMPRESSED_BYTES:
                return False, "decompression_bomb_detected", {
                    "uncompressed_bytes": total_uncompressed,
                    "max_allowed": MAX_TOTAL_UNCOMPRESSED_BYTES,
                    "reason": "Total uncompressed size exceeds maximum safe limit"
                }

            # Check compression ratio
            if total_compressed > 0:
                ratio = total_uncompressed / total_compressed
                if ratio > MAX_COMPRESSION_RATIO:
                    return False, "decompression_bomb_detected", {
                        "ratio": ratio,
                        "max_ratio": MAX_COMPRESSION_RATIO,
                        "reason": "Compression ratio exceeds safe threshold (possible zip bomb)"
                    }

            return True, "ok", {
                "file_count": file_count,
                "uncompressed_bytes": total_uncompressed,
                "compressed_bytes": total_compressed,
                "has_content_types": has_content_types,
            }

        except zipfile.BadZipFile as exc:
            return False, "corrupted_archive", {"error": str(exc)}
        except Exception as exc:
            logger.error("zip_inspection_error", error=str(exc))
            return False, "archive_inspection_failed", {"error": str(exc)}

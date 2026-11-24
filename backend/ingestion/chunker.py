"""
chunker.py — CVents.AI
Semantic Document Chunker.
Splits extracted document text into typed semantic chunks
(Education, Skills, Experience, Projects) using heading detection heuristics.
Prevents feeding entire monolithic documents to LLM extraction prompts.
"""

from enum import Enum
import re
from typing import Dict, List, Optional, Pattern, Tuple
from pydantic import BaseModel, ConfigDict, Field


class SectionType(str, Enum):
    """Canonical classification of document sections for targeted prompt extraction."""

    SKILLS = "skills"
    EXPERIENCE = "experience"
    PROJECTS = "projects"
    EDUCATION = "education"
    PUBLICATIONS = "publications"
    CERTIFICATIONS = "certifications"
    SUMMARY = "summary"
    OTHER = "other"


class DocumentChunk(BaseModel):
    """A semantic chunk of text representing one resume or document section."""

    model_config = ConfigDict(strict=True)

    chunk_id: str = Field(description="Unique chunk identifier, e.g. CHK-2026-0001")
    source_doc_id: str = Field(description="FK to SourceDocument.id")
    section_type: SectionType
    section_heading: str
    content: str = Field(min_length=1)
    page_number: Optional[int] = Field(default=None, ge=1)
    start_char: int = Field(default=0, ge=0)
    end_char: int = Field(default=0, ge=0)


# Pre-compiled heading signatures
HEADING_PATTERNS: Dict[SectionType, Pattern[str]] = {
    SectionType.SKILLS: re.compile(
        r"(?i)^[#\*\s-]*(?:technical\s+skills|skills\s*(?:&|and)\s*tools|core\s+competencies|technologies|tools\s*&?\s*technologies|skills)\s*[:#\*\s-]*$",
    ),
    SectionType.EXPERIENCE: re.compile(
        r"(?i)^[#\*\s-]*(?:work\s+experience|professional\s+experience|employment\s+history|career\s+history|work\s+history|experience)\s*[:#\*\s-]*$",
    ),
    SectionType.PROJECTS: re.compile(
        r"(?i)^[#\*\s-]*(?:key\s+projects|technical\s+projects|academic\s+projects|personal\s+projects|selected\s+projects|projects)\s*[:#\*\s-]*$",
    ),
    SectionType.EDUCATION: re.compile(
        r"(?i)^[#\*\s-]*(?:academic\s+background|education\s*(?:&|and)\s*training|academic\s+qualifications|education)\s*[:#\*\s-]*$",
    ),
    SectionType.CERTIFICATIONS: re.compile(
        r"(?i)^[#\*\s-]*(?:certifications\s*(?:&|and)\s*licenses|certifications|licenses|credentials)\s*[:#\*\s-]*$",
    ),
    SectionType.PUBLICATIONS: re.compile(
        r"(?i)^[#\*\s-]*(?:publications|research\s+papers|patents|articles)\s*[:#\*\s-]*$",
    ),
    SectionType.SUMMARY: re.compile(
        r"(?i)^[#\*\s-]*(?:professional\s+summary|executive\s+summary|about\s+me|profile|summary)\s*[:#\*\s-]*$",
    ),
}


class DocumentChunker:
    """
    Splits continuous document text into semantic section chunks.
    Ensures that each section is extracted by a dedicated, focused prompt.
    """

    @classmethod
    def classify_heading(cls, line: str) -> Optional[SectionType]:
        """Classifies a line as a section heading if it matches heading patterns."""
        clean_line = line.strip()
        if not clean_line or len(clean_line) > 60:
            return None

        for section_type, pattern in HEADING_PATTERNS.items():
            if pattern.match(clean_line):
                return section_type

        return None

    @classmethod
    def chunk(
        cls,
        text: str,
        source_doc_id: str = "SRC-2026-0001",
        page_number: Optional[int] = None,
    ) -> List[DocumentChunk]:
        """
        Parses document text, identifies section boundaries, and produces
        structured DocumentChunk objects.
        """
        lines = text.splitlines(keepends=True)
        chunks: List[DocumentChunk] = []

        current_type: SectionType = SectionType.SUMMARY
        current_heading: str = "Preamble"
        current_lines: List[str] = []
        chunk_counter = 1

        char_offset = 0
        section_start_offset = 0

        for line in lines:
            line_stripped = line.strip()
            detected_type = cls.classify_heading(line_stripped)

            if detected_type is not None:
                # Flush previous section chunk if it has accumulated content
                content_str = "".join(current_lines).strip()
                if content_str:
                    chunk_id = f"CHK-2026-{chunk_counter:04d}"
                    chunks.append(
                        DocumentChunk(
                            chunk_id=chunk_id,
                            source_doc_id=source_doc_id,
                            section_type=current_type,
                            section_heading=current_heading,
                            content=content_str,
                            page_number=page_number,
                            start_char=section_start_offset,
                            end_char=char_offset,
                        )
                    )
                    chunk_counter += 1

                # Start new section
                current_type = detected_type
                current_heading = line_stripped.strip("#*: \t")
                current_lines = []
                section_start_offset = char_offset
            else:
                current_lines.append(line)

            char_offset += len(line)

        # Flush final remaining section
        final_content = "".join(current_lines).strip()
        if final_content:
            chunk_id = f"CHK-2026-{chunk_counter:04d}"
            chunks.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    source_doc_id=source_doc_id,
                    section_type=current_type,
                    section_heading=current_heading,
                    content=final_content,
                    page_number=page_number,
                    start_char=section_start_offset,
                    end_char=char_offset,
                )
            )

        return chunks

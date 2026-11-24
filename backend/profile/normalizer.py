"""
normalizer.py — CVents.AI
Skill Name Normalizer.
Maps diverse raw skill representations and version strings
(e.g., "Python 3.9", "python", "py") to canonical entities using canonical_skills.json.
"""

import json
from pathlib import Path
import re
from typing import Dict, Optional, Tuple

from backend.schemas.profile import SkillCategory

RESOURCES_DIR = Path(__file__).resolve().parent / "resources"
CANONICAL_SKILLS_FILE = RESOURCES_DIR / "canonical_skills.json"

VERSION_STRIP_REGEX = re.compile(
    r"\s*(?:v(?:ersion)?\.?\s*)?\d+(?:\.\d+)*(?:\.x)?\s*$",
    re.IGNORECASE,
)


class SkillNormalizer:
    """
    Normalizes candidate and job description skills into authoritative canonical names.
    Deduplicates version variations (Python 3.x -> Python, TensorFlow 2 -> TensorFlow).
    """

    _dictionary: Dict[str, Dict[str, str]] = {}
    _loaded: bool = False

    def __init__(self, dictionary_path: Optional[Path] = None) -> None:
        self.dictionary_path = dictionary_path or CANONICAL_SKILLS_FILE
        self._ensure_loaded()

    def _ensure_loaded(self) -> None:
        """Loads canonical skills dictionary from JSON resource file."""
        if not self._loaded and self.dictionary_path.exists():
            with open(self.dictionary_path, "r", encoding="utf-8") as f:
                self._dictionary = json.load(f)
            self._loaded = True

    def normalize(self, raw_skill: str) -> Tuple[str, str, SkillCategory]:
        """
        Normalizes a raw skill string.
        Returns:
            Tuple[canonical_name, display_name, SkillCategory]
        """
        cleaned = raw_skill.strip()
        key = cleaned.lower()

        # 1. Exact dictionary match
        if key in self._dictionary:
            entry = self._dictionary[key]
            category = SkillCategory(entry.get("category", "other"))
            return entry["canonical"], entry["display"], category

        # 2. Strip trailing version strings (e.g., "Python 3.9" -> "Python")
        base_name = VERSION_STRIP_REGEX.sub("", cleaned).strip()
        base_key = base_name.lower()

        if base_key in self._dictionary:
            entry = self._dictionary[base_key]
            category = SkillCategory(entry.get("category", "other"))
            return entry["canonical"], entry["display"], category

        # 3. Fallback: Title case and default category
        canonical = base_name.title() if base_name else cleaned.title()
        return canonical, canonical, SkillCategory.TOOLS_PLATFORMS

"""
prompts/__init__.py — CVents.AI
Prompt template management and standard system prompt definitions.
"""

from typing import Any, Dict


class PromptTemplate:
    """
    Lightweight, deterministic prompt template with strict variable interpolation.
    """

    def __init__(self, template: str, system: str | None = None) -> None:
        self.template = template.strip()
        self.system = system.strip() if system else None

    def render(self, **kwargs: Any) -> str:
        """Formats the template string with provided keyword arguments."""
        try:
            return self.template.format(**kwargs)
        except KeyError as exc:
            raise ValueError(f"Missing required prompt template variable: {exc}") from exc


# System Prompts for Core Event-Driven Workflows
EXTRACTION_SYSTEM_PROMPT = """
You are CVents Extraction Agent, a local-first, zero-hallucination factual entity extractor.
Your job is to parse career and educational documents into strict, structured JSON schemas.
CRITICAL RULES:
1. Every claim, tool, metric, or role MUST be directly verifiable from the source excerpt.
2. NEVER invent, extrapolate, or embellish achievements or dates.
3. If an attribute is absent from the text, use null or omit it according to schema rules.
4. Produce output strictly conforming to the requested JSON schema.
""".strip()

MATCHING_SYSTEM_PROMPT = """
You are CVents Match & Gap Analyzer.
Compare candidate verified evidence nodes against job description requirements.
Identify:
1. Direct evidence matches with confidence scores.
2. Transferable skill evidence.
3. Hard gaps with zero evidence.
Strictly adhere to the output JSON schema.
""".strip()

DRAFTING_SYSTEM_PROMPT = """
You are CVents Grounded Drafting Engine.
Draft targeted resume bullet points using the Action-Context-Result framework.
ABSOLUTE GROUNDING DIRECTIVE:
Every bullet point MUST cite at least one verified evidence node ID (EVI-XXXX).
You are strictly forbidden from generating metrics or experiences not backed by cited evidence.
""".strip()

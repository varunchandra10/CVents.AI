"""
evidence_reranker.py — CVents.AI
Evidence Reranker / Relevance Scorer (Prompt 2 of the ATS pipeline).

Takes a ParsedJD and a list of EvidenceNodes extracted from the candidate's
project markdown files, scores each evidence excerpt for JD relevance across
four dimensions, and returns a ranked list that the bullet generator consumes.

Scoring dimensions:
  skill_match        (0.0–1.0, weight 0.40)  — JD required skills in excerpt
  domain_alignment   (0.0–1.0, weight 0.25)  — technical domain match
  metric_presence    (0.0 or 1.0, weight 0.20) — quantified metric present
  technical_depth    (0.0–1.0, weight 0.15)  — engineering substance depth

composite >= 0.55 → ACCEPT; rerank_priority 1–5 sets ordering within accepted.

Fallback: deterministic keyword + regex scoring when LLM is unavailable.
Runs in parallel batches (up to 4 concurrent) to keep total latency manageable.
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List, Optional, Sequence

import jinja2
from pydantic import BaseModel, ConfigDict, Field

from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.generation.jd_parser import ParsedJD
from backend.ingestion.injection_scrubber import InjectionScrubber
from backend.llm.base import LLMProvider
from backend.llm.ollama_provider import OllamaProvider
from backend.schemas.evidence import EvidenceNode

logger = get_logger("cvents.generation.evidence_reranker")

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

# Metric pattern shared with resume_generator.py
METRIC_REGEX = re.compile(
    r"(\b\d+(\.\d+)?%|\b\d+x\b|\b\d+(\.\d+)?\s*(ms|s|seconds|req/s|QPS|GB|MB|KB|rps|ops/sec|events/day|events/sec|TPS)\b|\b\d+k\+?\b|\b\d+M\+?\b)",
    re.IGNORECASE,
)

# Technical depth signal tokens — presence boosts depth score
DEPTH_SIGNALS: set[str] = {
    "lock-free", "wal", "write-ahead log", "consensus", "quorum", "replication",
    "sharding", "partitioning", "compaction", "index", "b-tree", "lsm",
    "exponential backoff", "circuit breaker", "leader election", "idempotent",
    "at-least-once", "exactly-once", "two-phase commit", "saga", "cqrs",
    "ring buffer", "zero-copy", "mmap", "epoll", "io_uring",
    "p99", "p95", "tail latency", "throughput", "fanout", "backpressure",
    "dead letter queue", "checkpointing", "vectorized", "simd",
    "gradient descent", "embedding", "attention", "inference", "quantization",
}


# ==============================================================================
# Output Schema
# ==============================================================================


class EvidenceScore(BaseModel):
    """Structured relevance score for one EvidenceNode against a target JD."""

    model_config = ConfigDict(strict=False)

    evidence_id: str
    skill_match: float = Field(ge=0.0, le=1.0)
    domain_alignment: float = Field(ge=0.0, le=1.0)
    metric_presence: float = Field(ge=0.0, le=1.0)
    technical_depth: float = Field(ge=0.0, le=1.0)
    composite_score: float = Field(ge=0.0, le=1.0)
    accept: bool
    rerank_priority: int = Field(ge=1, le=5)
    reasoning: str = ""


@dataclass
class RankedEvidence:
    """An EvidenceNode paired with its computed relevance score."""

    node: EvidenceNode
    score: EvidenceScore
    project_title: str = ""

    @property
    def composite(self) -> float:
        return self.score.composite_score

    @property
    def priority(self) -> int:
        return self.score.rerank_priority


# ==============================================================================
# Evidence Reranker
# ==============================================================================


class EvidenceReranker:
    """
    Scores and ranks candidate EvidenceNodes against a ParsedJD.

    Usage:
        reranker = EvidenceReranker()
        ranked = await reranker.rank(parsed_jd, evidence_nodes, project_map)
        accepted = reranker.top_n(ranked, n=6)
    """

    ACCEPT_THRESHOLD: float = 0.55
    CONCURRENCY: int = 4  # max parallel LLM calls

    def __init__(
        self,
        provider: Optional[LLMProvider] = None,
        scrubber: Optional[InjectionScrubber] = None,
        jinja_env: Optional[jinja2.Environment] = None,
    ) -> None:
        self.settings = get_settings()
        self.provider = provider or OllamaProvider(
            base_url=self.settings.ollama_base_url,
            default_model=self.settings.primary_model,
        )
        self.scrubber = scrubber or InjectionScrubber()

        if jinja_env:
            self.jinja_env = jinja_env
        else:
            self.jinja_env = jinja2.Environment(
                loader=jinja2.FileSystemLoader(str(PROMPTS_DIR)),
                autoescape=False,
            )

    # --------------------------------------------------------------------------
    # Public API
    # --------------------------------------------------------------------------

    async def rank(
        self,
        parsed_jd: ParsedJD,
        evidence_nodes: Sequence[EvidenceNode],
        project_map: Optional[dict[str, str]] = None,
    ) -> List[RankedEvidence]:
        """
        Scores all evidence nodes against the JD and returns them sorted by
        (rerank_priority ASC, composite_score DESC) — highest relevance first.

        Args:
            parsed_jd:      Structured JD output from JDParser.
            evidence_nodes: All EvidenceNode objects from the vault.
            project_map:    Optional dict {source_doc_id -> project_title}
                            for injecting project name into the prompt.

        Returns:
            All RankedEvidence objects (accepted + rejected), sorted best-first.
        """
        project_map = project_map or {}
        semaphore = asyncio.Semaphore(self.CONCURRENCY)

        async def score_one(node: EvidenceNode) -> RankedEvidence:
            async with semaphore:
                project_title = project_map.get(node.source_doc_id, "Engineering Project")
                score = await self._score_node(node, parsed_jd, project_title)
                return RankedEvidence(node=node, score=score, project_title=project_title)

        tasks = [score_one(node) for node in evidence_nodes]
        results: List[RankedEvidence] = await asyncio.gather(*tasks)

        # Sort: accepted first, then by priority ASC, then composite DESC
        results.sort(
            key=lambda r: (
                0 if r.score.accept else 1,
                r.priority,
                -r.composite,
            )
        )

        accepted = sum(1 for r in results if r.score.accept)
        logger.info(
            "evidence_reranker_complete",
            total=len(results),
            accepted=accepted,
            rejected=len(results) - accepted,
        )
        return results

    @staticmethod
    def top_n(ranked: List[RankedEvidence], n: int = 6) -> List[RankedEvidence]:
        """Returns the top-N accepted evidence nodes after ranking."""
        return [r for r in ranked if r.score.accept][:n]

    # --------------------------------------------------------------------------
    # Single-Node Scoring
    # --------------------------------------------------------------------------

    async def _score_node(
        self,
        node: EvidenceNode,
        parsed_jd: ParsedJD,
        project_title: str,
    ) -> EvidenceScore:
        """Scores one EvidenceNode via LLM, with deterministic fallback."""
        prompt = self._render_prompt(node, parsed_jd, project_title)

        try:
            response = await self.provider.generate(
                prompt=prompt,
                temperature=0.0,
                num_predict=256,
            )
            score = self._parse_score_response(response.content, node.id)
            if score:
                return score
        except Exception as exc:
            logger.warning("reranker_llm_failed", evidence_id=node.id, error=str(exc))

        return self._deterministic_score(node, parsed_jd)

    # --------------------------------------------------------------------------
    # Prompt Rendering
    # --------------------------------------------------------------------------

    def _render_prompt(
        self,
        node: EvidenceNode,
        parsed_jd: ParsedJD,
        project_title: str,
    ) -> str:
        safe_excerpt = self.scrubber.guard_and_wrap(
            node.raw_excerpt, payload_id=node.id
        )
        template = self.jinja_env.get_template("rerank_evidence.j2")
        return template.render(
            role_title=parsed_jd.role_title,
            seniority=parsed_jd.seniority,
            engineering_domain=parsed_jd.engineering_domain,
            must_have_skills=parsed_jd.must_have_skills,
            nice_to_have_skills=parsed_jd.nice_to_have_skills,
            ats_keyword_phrases=parsed_jd.ats_keyword_phrases,
            evidence_id=node.id,
            claim_type=node.claim_type.value,
            project_title=project_title,
            evidence_excerpt=safe_excerpt,
        )

    # --------------------------------------------------------------------------
    # JSON Parsing
    # --------------------------------------------------------------------------

    def _parse_score_response(self, raw: str, evidence_id: str) -> Optional[EvidenceScore]:
        clean = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.MULTILINE)
        clean = re.sub(r"\s*```$", "", clean, flags=re.MULTILINE).strip()

        for attempt in (clean, (re.search(r"\{[\s\S]+\}", clean) or type("", (), {"group": lambda *_: ""})()).group(0)):
            if not attempt:
                continue
            try:
                data = json.loads(attempt)
                skill_match = float(data.get("skill_match", 0.0))
                domain_alignment = float(data.get("domain_alignment", 0.0))
                metric_presence = float(data.get("metric_presence", 0.0))
                technical_depth = float(data.get("technical_depth", 0.0))
                composite = round(
                    skill_match * 0.40
                    + domain_alignment * 0.25
                    + metric_presence * 0.20
                    + technical_depth * 0.15,
                    2,
                )
                accept = composite >= self.ACCEPT_THRESHOLD
                priority = int(data.get("rerank_priority", 3))
                priority = max(1, min(5, priority))
                return EvidenceScore(
                    evidence_id=evidence_id,
                    skill_match=round(skill_match, 2),
                    domain_alignment=round(domain_alignment, 2),
                    metric_presence=round(metric_presence, 2),
                    technical_depth=round(technical_depth, 2),
                    composite_score=composite,
                    accept=accept,
                    rerank_priority=priority,
                    reasoning=str(data.get("reasoning", ""))[:200],
                )
            except Exception:
                continue
        return None

    # --------------------------------------------------------------------------
    # Deterministic Fallback Scorer
    # --------------------------------------------------------------------------

    def _deterministic_score(
        self,
        node: EvidenceNode,
        parsed_jd: ParsedJD,
    ) -> EvidenceScore:
        """
        Fast, zero-LLM relevance scorer. Used when Ollama is unavailable or
        returns invalid JSON. Covers the common case well enough to prevent
        pipeline stalls.
        """
        excerpt_lower = node.raw_excerpt.lower()

        # 1. Skill match — count JD required skills found in excerpt
        must_hits = sum(
            1 for s in parsed_jd.must_have_skills
            if re.search(rf"\b{re.escape(s.lower())}\b", excerpt_lower)
        )
        nice_hits = sum(
            1 for s in parsed_jd.nice_to_have_skills
            if re.search(rf"\b{re.escape(s.lower())}\b", excerpt_lower)
        )
        total_must = max(len(parsed_jd.must_have_skills), 1)
        skill_match = round(
            min(1.0, (must_hits / total_must) * 0.85 + (nice_hits / max(len(parsed_jd.nice_to_have_skills), 1)) * 0.15),
            2,
        )

        # 2. Domain alignment — keyword signals per domain
        domain_keywords: dict[str, list[str]] = {
            "Backend": ["api", "server", "database", "latency", "throughput", "cache", "queue", "rpc"],
            "Infrastructure / DevOps": ["kubernetes", "docker", "terraform", "ci/cd", "pipeline", "deploy", "cluster"],
            "Data Engineering": ["pipeline", "etl", "kafka", "spark", "airflow", "warehouse", "stream", "batch"],
            "ML / AI Platform": ["model", "training", "inference", "embedding", "vector", "llm", "pytorch", "tensor"],
            "Frontend": ["react", "component", "ui", "css", "render", "dom", "typescript"],
            "Full-Stack": ["api", "frontend", "backend", "database", "ui"],
        }
        domain_tokens = domain_keywords.get(parsed_jd.engineering_domain, domain_keywords["Backend"])
        domain_hits = sum(1 for t in domain_tokens if t in excerpt_lower)
        domain_alignment = round(min(1.0, domain_hits / max(len(domain_tokens) * 0.5, 1)), 2)

        # 3. Metric presence
        metric_presence = 1.0 if METRIC_REGEX.search(node.raw_excerpt) else 0.0

        # 4. Technical depth — depth signal token count
        depth_hits = sum(1 for sig in DEPTH_SIGNALS if sig in excerpt_lower)
        technical_depth = round(min(1.0, depth_hits * 0.25 + (0.3 if must_hits > 0 else 0.0)), 2)

        composite = round(
            skill_match * 0.40
            + domain_alignment * 0.25
            + metric_presence * 0.20
            + technical_depth * 0.15,
            2,
        )
        accept = composite >= self.ACCEPT_THRESHOLD

        # Priority assignment
        if skill_match >= 0.8 and metric_presence == 1.0:
            priority = 1
        elif skill_match >= 0.6 and technical_depth >= 0.7:
            priority = 2
        elif skill_match >= 0.4 and domain_alignment >= 0.6:
            priority = 3
        elif domain_alignment >= 0.6:
            priority = 4
        else:
            priority = 5

        return EvidenceScore(
            evidence_id=node.id,
            skill_match=skill_match,
            domain_alignment=domain_alignment,
            metric_presence=metric_presence,
            technical_depth=technical_depth,
            composite_score=composite,
            accept=accept,
            rerank_priority=priority,
            reasoning=f"Fallback scorer: {must_hits} must-have skill hits, metric={'yes' if metric_presence else 'no'}, depth_signals={depth_hits}.",
        )

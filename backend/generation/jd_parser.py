"""
jd_parser.py — CVents.AI
Job Description Parser (Prompt 1 of the ATS pipeline).

Takes raw JD text and extracts structured signal:
  - Role title, seniority, engineering domain
  - Must-have and nice-to-have hard skills
  - ATS keyword phrases for downstream bullet and summary generation
  - Company name and inferred team context

Output (ParsedJD) feeds directly into:
  - match_evidence_to_jd  (evidence reranker)
  - draft_technical_bullet.j2  (keyword injection into bullets)
  - draft_resume_summary.j2    (profile statement)
  - draft_cover_letter.j2      (requirements injection)
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, List, Literal, Optional

import jinja2
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.ingestion.injection_scrubber import InjectionScrubber
from backend.llm.ollama_provider import OllamaProvider
from backend.llm.base import LLMProvider

logger = get_logger("cvents.generation.jd_parser")

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

SeniorityLevel = Literal["Intern", "Junior", "Mid", "Senior", "Staff", "Principal", "Director"]

ENGINEERING_DOMAINS = {
    "Backend",
    "Frontend",
    "Full-Stack",
    "Infrastructure / DevOps",
    "Data Engineering",
    "ML / AI Platform",
    "Mobile",
    "Security",
    "Embedded / Systems",
    "Generalist",
}


# ==============================================================================
# Output Schema
# ==============================================================================


class ParsedJD(BaseModel):
    """
    Structured output of the JD Parser.
    Every downstream prompt in the pipeline consumes fields from this model.
    """

    model_config = ConfigDict(strict=False)

    role_title: str = Field(
        min_length=2,
        max_length=100,
        description="Exact role title as written in the JD.",
    )
    seniority: SeniorityLevel = Field(
        default="Mid",
        description="Inferred seniority level from explicit label or implicit signals.",
    )
    engineering_domain: str = Field(
        default="Backend",
        description="Primary engineering domain the role belongs to.",
    )
    company_name: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Hiring company name as written in the JD. Null if not stated.",
    )
    must_have_skills: List[str] = Field(
        default_factory=list,
        description="Hard skills explicitly required by the JD. Max 15.",
    )
    nice_to_have_skills: List[str] = Field(
        default_factory=list,
        description="Skills marked preferred, bonus, or nice to have. Max 10.",
    )
    ats_keyword_phrases: List[str] = Field(
        default_factory=list,
        description=(
            "Multi-word domain concept phrases the ATS will scan for. "
            "These flow into resume summary and bullet context for keyword density."
        ),
    )
    inferred_team_context: str = Field(
        default="",
        max_length=200,
        description="One sentence describing what the team builds, inferred from JD.",
    )

    @field_validator("must_have_skills", mode="before")
    @classmethod
    def cap_must_have(cls, v: Any) -> Any:
        if isinstance(v, list):
            return [str(s).strip() for s in v[:15] if s]
        return v

    @field_validator("nice_to_have_skills", mode="before")
    @classmethod
    def cap_nice_to_have(cls, v: Any) -> Any:
        if isinstance(v, list):
            return [str(s).strip() for s in v[:10] if s]
        return v

    @field_validator("ats_keyword_phrases", mode="before")
    @classmethod
    def cap_ats_phrases(cls, v: Any) -> Any:
        if isinstance(v, list):
            return [str(s).strip().lower() for s in v[:15] if s]
        return v

    @field_validator("engineering_domain", mode="before")
    @classmethod
    def normalize_domain(cls, v: Any) -> Any:
        if isinstance(v, str) and v in ENGINEERING_DOMAINS:
            return v
        # Fuzzy match to known domains
        v_lower = str(v).lower()
        for domain in ENGINEERING_DOMAINS:
            if domain.lower() in v_lower or v_lower in domain.lower():
                return domain
        return "Backend"

    @property
    def all_skills(self) -> List[str]:
        """Union of must-have and nice-to-have — full skill signal for matching."""
        seen: set[str] = set()
        result: List[str] = []
        for s in self.must_have_skills + self.nice_to_have_skills:
            key = s.lower()
            if key not in seen:
                seen.add(key)
                result.append(s)
        return result

    @property
    def ats_keyword_set(self) -> set[str]:
        """Lowercase phrase set for fast membership checks in gap analysis."""
        return {p.lower() for p in self.ats_keyword_phrases}


# ==============================================================================
# JD Parser
# ==============================================================================


class JDParser:
    """
    Parses a raw job description into a ParsedJD using a local Ollama LLM.
    Falls back to regex-based extraction if the LLM call fails or returns
    malformed JSON.
    """

    # Broad tech vocabulary for regex fallback — merged from projects at runtime
    _DEFAULT_TECH_CATALOG: List[str] = [
        # Languages
        "Go", "Python", "Rust", "C++", "Java", "TypeScript", "JavaScript", "Scala", "Ruby",
        # Backend / API
        "FastAPI", "Flask", "Django", "gRPC", "REST", "GraphQL", "Gin", "Fiber",
        # Data / Streaming
        "Kafka", "Flink", "Spark", "Airflow", "dbt", "Redshift", "BigQuery", "ClickHouse",
        "Kinesis", "Pulsar", "RabbitMQ", "NATS",
        # Databases
        "PostgreSQL", "MySQL", "SQLite", "Redis", "MongoDB", "Cassandra", "DynamoDB",
        "Elasticsearch", "Pinecone", "Chroma", "Weaviate", "RocksDB",
        # Infra / Cloud
        "Docker", "Kubernetes", "Terraform", "Ansible", "AWS", "GCP", "Azure",
        "Linux", "Nginx", "HAProxy", "Envoy", "Istio", "Prometheus", "Grafana", "OpenTelemetry",
        # ML / AI
        "PyTorch", "TensorFlow", "scikit-learn", "LangChain", "LangGraph", "LlamaIndex",
        "HuggingFace", "Ollama", "ONNX", "CUDA", "Ray", "NLP", "Natural Language Processing",
        "RAG", "Retrieval-Augmented Generation", "LLM", "Large Language Models",
        "Computer Vision",
        # Consensus / Distributed
        "Raft", "Paxos", "etcd", "ZooKeeper",
        # Frontend / Full-Stack
        "React", "Vue", "Next.js", "Node.js", "Express", "Vite", "Tailwind", "Playwright",
        # DevOps
        "GitHub Actions", "GitLab CI", "Jenkins", "ArgoCD", "Helm", "Cloud Run",
        # Protocols
        "WebSocket", "SSE", "MQTT", "HTTP/2", "eBPF",
    ]

    _ACRONYM_PAIRS: Dict[str, str] = {
        "nlp": "Natural Language Processing (NLP)",
        "natural language processing": "Natural Language Processing (NLP)",
        "rag": "Retrieval-Augmented Generation (RAG)",
        "retrieval-augmented generation": "Retrieval-Augmented Generation (RAG)",
        "llm": "Large Language Models (LLM)",
        "large language models": "Large Language Models (LLM)",
        "cv": "Computer Vision (CV)",
        "computer vision": "Computer Vision (CV)",
        "ci/cd": "Continuous Integration and Deployment (CI/CD)",
    }

    @classmethod
    def expand_acronym_pairs(cls, skills: List[str]) -> List[str]:
        """Normalizes key technical acronyms to 'Full Name (ACRONYM)' once, deduplicated."""
        seen: set[str] = set()
        out: List[str] = []
        for s in skills:
            key = s.strip().lower()
            mapped = cls._ACRONYM_PAIRS.get(key, s.strip())
            norm_key = mapped.lower()
            if norm_key and norm_key not in seen:
                seen.add(norm_key)
                out.append(mapped)
        return out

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

    def _render_prompt(self, jd_text: str) -> str:
        """Renders parse_jd.j2 with injection-guarded JD text."""
        safe_jd = self.scrubber.guard_and_wrap(jd_text, payload_id="JD-INPUT")
        template = self.jinja_env.get_template("parse_jd.j2")
        return template.render(jd_text=safe_jd)

    async def parse(self, jd_text: str) -> ParsedJD:
        """
        Primary entry point. Sends the JD through the LLM and returns a validated ParsedJD.
        Falls back to regex extraction if LLM fails or JSON is malformed.
        """
        if not jd_text or not jd_text.strip():
            logger.warning("jd_parser_empty_input")
            return self._regex_fallback(jd_text or "")

        prompt = self._render_prompt(jd_text.strip())

        try:
            response = await self.provider.generate(
                prompt=prompt,
                temperature=0.0,
                num_predict=1024,
            )
            raw_text = response.content.strip()
            parsed = self._parse_json_response(raw_text)
            if parsed:
                logger.info(
                    "jd_parsed_by_llm",
                    role=parsed.role_title,
                    seniority=parsed.seniority,
                    domain=parsed.engineering_domain,
                    must_have_count=len(parsed.must_have_skills),
                    ats_phrase_count=len(parsed.ats_keyword_phrases),
                )
                return parsed
        except Exception as exc:
            logger.warning("jd_llm_parse_failed", error=str(exc))

        logger.info("jd_parser_using_regex_fallback")
        return self._regex_fallback(jd_text)

    # --------------------------------------------------------------------------
    # JSON Extraction
    # --------------------------------------------------------------------------

    def _parse_json_response(self, raw: str) -> Optional[ParsedJD]:
        """
        Extracts and validates JSON from raw LLM output.
        Handles cases where the model wraps JSON in markdown fences.
        """
        # Strip markdown code fences if present
        clean = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.MULTILINE)
        clean = re.sub(r"\s*```$", "", clean, flags=re.MULTILINE).strip()

        # Try direct parse
        try:
            data = json.loads(clean)
            return ParsedJD.model_validate(data)
        except Exception:
            pass

        # Try extracting JSON object from surrounding text
        match = re.search(r"\{[\s\S]+\}", clean)
        if match:
            try:
                data = json.loads(match.group(0))
                return ParsedJD.model_validate(data)
            except Exception as exc:
                logger.warning("jd_json_extraction_failed", error=str(exc), snippet=clean[:300])

        return None

    # --------------------------------------------------------------------------
    # Regex Fallback
    # --------------------------------------------------------------------------

    def _regex_fallback(self, jd_text: str) -> ParsedJD:
        """
        Deterministic regex-based JD extraction used when the LLM is unavailable
        or returns invalid output. Guarantees a non-null ParsedJD is always returned.
        """
        jd_lower = jd_text.lower()

        # Role title: first line or first quoted heading
        role_title = "Software Engineer"
        lines = [l.strip() for l in jd_text.splitlines() if l.strip()]
        for line in lines[:5]:
            if any(kw in line.lower() for kw in ["engineer", "developer", "architect", "scientist", "analyst"]):
                role_title = line[:100]
                break

        # Seniority
        seniority: SeniorityLevel = "Mid"
        if re.search(r"\bprincipal\b", jd_lower):
            seniority = "Principal"
        elif re.search(r"\bstaff\b", jd_lower):
            seniority = "Staff"
        elif re.search(r"\bsenior\b", jd_lower):
            seniority = "Senior"
        elif re.search(r"\bjunior\b|\bentry[- ]level\b", jd_lower):
            seniority = "Junior"
        elif re.search(r"\bintern\b", jd_lower):
            seniority = "Intern"

        # Engineering domain
        domain = "Backend"
        domain_signals = {
            "ML / AI Platform": ["machine learning", "llm", "model training", "mlops", "pytorch", "tensorflow", "embeddings", "rag"],
            "Data Engineering": ["data pipeline", "etl", "dbt", "airflow", "spark", "data warehouse", "clickhouse"],
            "Infrastructure / DevOps": ["kubernetes", "terraform", "ci/cd", "devops", "sre", "infrastructure", "platform engineer"],
            "Frontend": ["react", "vue", "angular", "frontend", "ui engineer", "css", "next.js"],
            "Full-Stack": ["full-stack", "fullstack", "full stack"],
            "Security": ["security engineer", "appsec", "penetration", "cryptography"],
            "Mobile": ["android", "ios", "flutter", "react native", "mobile engineer"],
        }
        for d, signals in domain_signals.items():
            if any(s in jd_lower for s in signals):
                domain = d
                break

        # Must-have skills: scan tech catalog against JD and expand key acronyms
        found_skills: List[str] = []
        for tech in self._DEFAULT_TECH_CATALOG:
            if re.search(rf"\b{re.escape(tech)}\b", jd_text, re.IGNORECASE):
                found_skills.append(tech)
        found_skills = self.expand_acronym_pairs(found_skills)

        # Company name: heuristic
        company_name: Optional[str] = None
        m = re.search(r"(?:at|join|about)\s+([A-Z][a-zA-Z0-9\.\s]{2,25})(?:\s*,|\s*\.|\s*\n)", jd_text)
        if m:
            company_name = m.group(1).strip()

        # ATS phrases: only include domain phrases that actually appear in the JD text
        ats_defaults = {
            "Backend": ["distributed systems", "microservices architecture", "low-latency apis",
                        "horizontal scalability", "observability and monitoring", "fault tolerance"],
            "ML / AI Platform": ["retrieval-augmented generation", "vector embeddings", "model serving",
                                 "mlops pipelines", "inference optimization", "feature engineering"],
            "Data Engineering": ["real-time data processing", "event-driven architecture",
                                 "data lineage", "stream processing", "batch pipelines"],
            "Infrastructure / DevOps": ["infrastructure as code", "ci/cd pipelines",
                                        "container orchestration", "platform reliability", "gitops"],
        }
        candidate_phrases = ats_defaults.get(domain, ats_defaults["Backend"])
        ats_phrases = [p for p in candidate_phrases if p in jd_lower]

        return ParsedJD(
            role_title=role_title,
            seniority=seniority,
            engineering_domain=domain,
            company_name=company_name,
            must_have_skills=found_skills[:15],
            nice_to_have_skills=[],
            ats_keyword_phrases=ats_phrases,
            inferred_team_context="",
        )

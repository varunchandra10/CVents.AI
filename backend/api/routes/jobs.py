"""
jobs.py — CVents.AI
API Router for Job Description Ingestion and Analysis.
Allows users to paste raw JD text or upload JD documents,
triggers GBNF-constrained requirement extraction, and queries stored job records.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.engine import Engine

from backend.api.routes.vault import get_vault_store
from backend.core.config import Settings, get_settings
from backend.core.logging import get_logger
from backend.database.connection import get_engine
from backend.ingestion.markdown_store import MarkdownProjectStore
from backend.intelligence.jd_analyzer import JobDescriptionAnalyzer
from backend.intelligence.matcher import EvidenceMatcher
from backend.schemas.evidence import VerificationStatus
from backend.schemas.jobs import (
    JobAnalysisStatus,
    JobDescription,
    JobRequirement,
    MatchedRequirement,
    MatchResult,
    MatchType,
    RequirementType,
    RetrievalMethod,
)

logger = get_logger("cvents.api.routes.jobs")

router = APIRouter(prefix="/jobs", tags=["Job Intelligence"])

# Global shared analyzer instance
_ANALYZER_INSTANCE: Optional[JobDescriptionAnalyzer] = None


def get_jd_analyzer(settings: Settings = Depends(get_settings)) -> JobDescriptionAnalyzer:
    global _ANALYZER_INSTANCE
    if _ANALYZER_INSTANCE is None:
        try:
            engine = get_engine(settings.db_path)
        except Exception:
            engine = None
        _ANALYZER_INSTANCE = JobDescriptionAnalyzer(engine=engine)
    return _ANALYZER_INSTANCE


def set_jd_analyzer(analyzer: Optional[JobDescriptionAnalyzer]) -> None:
    global _ANALYZER_INSTANCE
    _ANALYZER_INSTANCE = analyzer


class JobAnalyzeRequest(BaseModel):
    raw_text: str = Field(min_length=50, description="Raw job description text.")
    company_name: Optional[str] = None
    role_title: Optional[str] = None


class JobSummary(BaseModel):
    id: str
    company_name: str
    role_title: str
    location: Optional[str] = None
    is_remote: bool
    mandatory_count: int
    preferred_count: int
    ats_keyword_count: int
    imported_at: str


@router.post("/analyze", response_model=JobDescription)
async def analyze_job(
    payload: JobAnalyzeRequest,
    analyzer: JobDescriptionAnalyzer = Depends(get_jd_analyzer),
) -> JobDescription:
    """
    Analyzes raw job description text, runs injection checks,
    and returns structured JobDescription with atomic requirements.
    """
    job = await analyzer.analyze(
        raw_text=payload.raw_text,
        company_name_override=payload.company_name,
        role_title_override=payload.role_title,
    )
    return job


@router.get("", response_model=List[JobSummary])
async def list_jobs(
    settings: Settings = Depends(get_settings),
) -> List[JobSummary]:
    """Returns summaries of all analyzed job descriptions."""
    engine = get_engine(settings.db_path)
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT 
                    j.id, j.company_name, j.role_title, j.location, j.is_remote,
                    j.imported_at,
                    (SELECT count(*) FROM job_requirements r WHERE r.job_id = j.id AND r.requirement_type = 'mandatory') as mandatory_count,
                    (SELECT count(*) FROM job_requirements r WHERE r.job_id = j.id AND r.requirement_type = 'preferred') as preferred_count,
                    j.extracted_ats_keywords
                FROM job_descriptions j
                ORDER BY j.imported_at DESC
            """)
        ).mappings().all()

        summaries: List[JobSummary] = []
        for r in rows:
            import json

            keywords = json.loads(r["extracted_ats_keywords"]) if r["extracted_ats_keywords"] else []
            summaries.append(
                JobSummary(
                    id=r["id"],
                    company_name=r["company_name"],
                    role_title=r["role_title"],
                    location=r["location"],
                    is_remote=bool(r["is_remote"]),
                    mandatory_count=r["mandatory_count"],
                    preferred_count=r["preferred_count"],
                    ats_keyword_count=len(keywords),
                    imported_at=str(r["imported_at"]),
                )
            )
        return summaries


@router.get("/{job_id}", response_model=Dict[str, Any])
async def get_job(
    job_id: str,
    settings: Settings = Depends(get_settings),
) -> Dict[str, Any]:
    """Retrieves full details of a specific JobDescription."""
    engine = get_engine(settings.db_path)
    with engine.connect() as conn:
        job_row = conn.execute(
            text("SELECT * FROM job_descriptions WHERE id = :id"),
            {"id": job_id},
        ).mappings().first()

        if not job_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"JobDescription '{job_id}' not found.",
            )

        req_rows = conn.execute(
            text("SELECT * FROM job_requirements WHERE job_id = :id ORDER BY requirement_type, id"),
            {"id": job_id},
        ).mappings().all()

        import json

        data = dict(job_row)
        data["mandatory_skills"] = json.loads(data["mandatory_skills"])
        data["preferred_skills"] = json.loads(data["preferred_skills"])
        data["extracted_ats_keywords"] = json.loads(data["extracted_ats_keywords"])
        data["education_requirements"] = json.loads(data["education_requirements"])
        data["requirements"] = [
            {
                "id": r["id"],
                "raw_text": r["raw_text"],
                "requirement_type": r["requirement_type"],
                "category": r["category"],
                "keywords": json.loads(r["keywords"]) if r["keywords"] else [],
                "years_required": r["years_required"],
            }
            for r in req_rows
        ]
        return data


@router.post("/{job_id}/match", response_model=MatchResult)
async def match_job_with_evidence(
    job_id: str,
    settings: Settings = Depends(get_settings),
    vault_store: MarkdownProjectStore = Depends(get_vault_store),
) -> MatchResult:
    """
    Matches the specified target job requirements against candidate project evidence.
    Classifies into DIRECT_MATCH, PARTIAL_MATCH, or GAP.
    """
    engine = get_engine(settings.db_path)
    # Retrieve job details
    with engine.connect() as conn:
        job_row = conn.execute(
            text("SELECT * FROM job_descriptions WHERE id = :id"),
            {"id": job_id},
        ).mappings().first()

        if not job_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"JobDescription '{job_id}' not found.",
            )

        req_rows = conn.execute(
            text("SELECT * FROM job_requirements WHERE job_id = :id ORDER BY requirement_type, id"),
            {"id": job_id},
        ).mappings().all()

        import json

        mandatory_reqs: List[JobRequirement] = []
        preferred_reqs: List[JobRequirement] = []

        for r in req_rows:
            kw = json.loads(r["keywords"]) if r["keywords"] else []
            req_obj = JobRequirement(
                id=r["id"],
                raw_text=r["raw_text"],
                normalized_text=r["normalized_text"],
                requirement_type=RequirementType(r["requirement_type"]),
                category=r["category"],
                keywords=kw,
                years_required=r["years_required"],
            )
            if req_obj.requirement_type == RequirementType.MANDATORY:
                mandatory_reqs.append(req_obj)
            else:
                preferred_reqs.append(req_obj)

        job_doc = JobDescription(
            id=job_row["id"],
            company_name=job_row["company_name"],
            role_title=job_row["role_title"],
            location=job_row["location"],
            is_remote=bool(job_row["is_remote"]),
            raw_text=job_row["raw_text"],
            sha256_hash=job_row["sha256_hash"],
            source_file_path=job_row["source_file_path"],
            analysis_status=JobAnalysisStatus(job_row["analysis_status"]),
            mandatory_requirements=mandatory_reqs,
            preferred_requirements=preferred_reqs,
            extracted_ats_keywords=json.loads(job_row["extracted_ats_keywords"]),
            experience_years_required=job_row["experience_years_required"],
            education_requirements=json.loads(job_row["education_requirements"]),
            imported_at=datetime.fromisoformat(str(job_row["imported_at"])),
            analysis_completed_at=datetime.fromisoformat(str(job_row["analysis_completed_at"]))
            if job_row["analysis_completed_at"]
            else None,
            injection_scan_passed=bool(job_row["injection_scan_passed"]),
        )

    # Get evidence nodes from vault_store or DB
    evidence_nodes = vault_store.get_evidence_nodes()
    matcher = EvidenceMatcher(engine=engine)
    report = matcher.match(job=job_doc, evidence_nodes=evidence_nodes)
    return report


@router.get("/{job_id}/match", response_model=MatchResult)
async def get_latest_job_match(
    job_id: str,
    settings: Settings = Depends(get_settings),
) -> MatchResult:
    """Retrieves latest MatchResult for the specified job."""
    engine = get_engine(settings.db_path)
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT * FROM match_results WHERE job_id = :job_id ORDER BY generated_at DESC LIMIT 1"),
            {"job_id": job_id},
        ).mappings().first()

        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No match report found for job '{job_id}'.",
            )

        import json

        def _parse_matched_reqs(raw_json_str: str) -> List[MatchedRequirement]:
            items = json.loads(raw_json_str) if raw_json_str else []
            parsed: List[MatchedRequirement] = []
            for it in items:
                parsed.append(
                    MatchedRequirement(
                        requirement_id=it["requirement_id"],
                        requirement_text=it["requirement_text"],
                        requirement_type=RequirementType(it["requirement_type"]),
                        match_type=MatchType(it["match_type"]),
                        retrieval_method=RetrievalMethod(it["retrieval_method"]) if it.get("retrieval_method") else None,
                        matched_profile_entity=it.get("matched_profile_entity"),
                        evidence_ids=it.get("evidence_ids", []),
                        evidence_verification_status=VerificationStatus(it["evidence_verification_status"])
                        if it.get("evidence_verification_status")
                        else None,
                        similarity_score=it.get("similarity_score"),
                        gap_explanation=it.get("gap_explanation"),
                        tailoring_note=it.get("tailoring_note"),
                    )
                )
            return parsed

        return MatchResult(
            id=row["id"],
            job_id=row["job_id"],
            profile_id=row["profile_id"],
            profile_revision=row["profile_revision"],
            direct_matches=_parse_matched_reqs(row["direct_matches"]),
            partial_matches=_parse_matched_reqs(row["partial_matches"]),
            mandatory_gaps=_parse_matched_reqs(row["mandatory_gaps"]),
            preferred_gaps=_parse_matched_reqs(row["preferred_gaps"]),
            mandatory_coverage_pct=float(row["mandatory_coverage_pct"]),
            keyword_coverage_pct=float(row["keyword_coverage_pct"]),
            user_review_status=row["user_review_status"],
            generated_at=datetime.fromisoformat(str(row["generated_at"])),
            reviewed_at=datetime.fromisoformat(str(row["reviewed_at"])) if row["reviewed_at"] else None,
        )


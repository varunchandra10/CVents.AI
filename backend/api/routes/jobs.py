"""
jobs.py — CVents.AI
API Router for Job Description Ingestion and Analysis.
Allows users to paste raw JD text or upload JD documents,
triggers GBNF-constrained requirement extraction, and queries stored job records.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.engine import Engine

from backend.core.config import Settings, get_settings
from backend.core.logging import get_logger
from backend.database.connection import get_engine
from backend.intelligence.jd_analyzer import JobDescriptionAnalyzer
from backend.schemas.jobs import JobDescription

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

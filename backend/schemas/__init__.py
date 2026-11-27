"""
schemas/__init__.py — CareerForge AI
Public API of the schemas package.

Import from this module for clean, stable references:
    from backend.schemas import EvidenceNode, VerificationStatus, ResumePayload

Dependency load order (bottom-up, leaf → root):
    1. evidence.py         — VerificationStatus, ClaimType, EvidenceNode
    2. source_documents.py — DocumentFileType, IngestionStatus, SourceDocument
    3. profile.py          — CareerLevel, SkillCategory, Skill, Education, Project, ...
    4. jobs.py             — RequirementType, MatchType, JobDescription, MatchResult
    5. generation.py       — ArtifactType, ApprovalStatus, BulletPoint, ResumePayload, ...
    6. application.py      — ApplicationStatus, Application, ...
    7. events.py           — WorkflowState, EventType, WorkflowEvent, ...
    8. guardrails.py       — ArmorResult, InjectionScanResult, EntailmentResult, ...
"""

# --- evidence ---
from backend.schemas.evidence import (
    ClaimType,
    EvidenceNode,
    EvidenceNodeCreate,
    EvidenceStatusUpdate,
    VerificationStatus,
)

# --- source_documents ---
from backend.schemas.source_documents import (
    DocumentFileType,
    ExtractionResult,
    ExtractionWarning,
    IngestionStatus,
    RejectionReason,
    SourceDocument,
    SourceDocumentCreate,
    WarningSeverity,
)

# --- profile ---
from backend.schemas.profile import (
    CareerLevel,
    CareerProfile,
    ContactInfo,
    Education,
    EducationStatus,
    Experience,
    Project,
    ProjectBullet,
    ProjectCategory,
    PublicationStatus,
    Research,
    Skill,
    SkillCategory,
    SkillProficiency,
)

# --- jobs ---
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

# --- generation ---
from backend.schemas.generation import (
    ApprovalStatus,
    ArtifactType,
    BulletPoint,
    CoverLetterPayload,
    CoverLetterRenderRequest,
    DocumentRenderRequest,
    DocumentVersion,
    LinkedInAudience,
    LinkedInPayload,
    OutputFormat,
    ResumePayload,
    ResumeRenderBullet,
    ResumeRenderSection,
    ResumeSection,
    ResumeTemplate,
)

# --- application ---
from backend.schemas.application import (
    Application,
    ApplicationNote,
    ApplicationStatus,
    ApplicationStatusUpdate,
    LinkedDocumentVersions,
    StatusHistoryEntry,
    TERMINAL_STATUSES,
    VALID_TRANSITIONS,
)

# --- events ---
from backend.schemas.events import (
    EventType,
    StageId,
    StageStatus,
    TERMINAL_WORKFLOW_STATES,
    WorkflowEvent,
    WorkflowEventBatch,
    WorkflowRun,
    WorkflowState,
)

# --- guardrails ---
from backend.schemas.guardrails import (
    ArmorResult,
    ATSCheckCode,
    ATSCheckItem,
    ATSCheckResult,
    AtomicClaim,
    EntailmentLabel,
    EntailmentResult,
    GroundednessReport,
    InjectionScanResult,
    InjectionSeverity,
    PIIEntityType,
    PIIRedactionReport,
    SchemaRepairResult,
)

__all__ = [
    # evidence
    "ClaimType", "EvidenceNode", "EvidenceNodeCreate", "EvidenceStatusUpdate",
    "VerificationStatus",
    # source_documents
    "DocumentFileType", "ExtractionResult", "ExtractionWarning", "IngestionStatus",
    "RejectionReason", "SourceDocument", "SourceDocumentCreate", "WarningSeverity",
    # profile
    "CareerLevel", "CareerProfile", "ContactInfo", "Education", "EducationStatus",
    "Experience", "Project", "ProjectBullet", "ProjectCategory", "PublicationStatus",
    "Research", "Skill", "SkillCategory", "SkillProficiency",
    # jobs
    "JobAnalysisStatus", "JobDescription", "JobRequirement", "MatchedRequirement",
    "MatchResult", "MatchType", "RequirementType", "RetrievalMethod",
    # generation
    "ApprovalStatus", "ArtifactType", "BulletPoint", "CoverLetterPayload",
    "DocumentVersion", "LinkedInAudience", "LinkedInPayload", "OutputFormat",
    "ResumePayload", "ResumeSection", "ResumeTemplate",
    # application
    "Application", "ApplicationNote", "ApplicationStatus", "ApplicationStatusUpdate",
    "LinkedDocumentVersions", "StatusHistoryEntry", "TERMINAL_STATUSES", "VALID_TRANSITIONS",
    # events
    "EventType", "StageId", "StageStatus", "TERMINAL_WORKFLOW_STATES",
    "WorkflowEvent", "WorkflowEventBatch", "WorkflowRun", "WorkflowState",
    # guardrails
    "ArmorResult", "ATSCheckCode", "ATSCheckItem", "ATSCheckResult",
    "AtomicClaim", "EntailmentLabel", "EntailmentResult", "GroundednessReport",
    "InjectionScanResult", "InjectionSeverity", "PIIEntityType", "PIIRedactionReport",
    "SchemaRepairResult",
]

"""
application.py — CareerForge AI
Schema: Application, ApplicationStatus, StatusHistoryEntry, ApplicationNote.

An Application is the top-level record that links together:
  - The target job (preserved as a snapshot hash)
  - The career profile revision used
  - The exact resume and cover letter document versions submitted

Design rules:
    - Application records are APPEND-ONLY after submission.
      You can add notes and update status, but cannot modify historical data.
    - Changing the career profile does NOT modify existing application records.
      This is enforced at the service layer, but the schema makes it explicit
      via profile_revision (a point-in-time integer, not a live FK).
    - document_version_ids links to DocumentVersion records in the Artifact Vault.
      Those records are immutable. This guarantees you always know exactly what
      you submitted.
    - status_history records every status transition with a timestamp.
      History is append-only; no entry may be deleted.

Dependency graph position: imports from generation.py (ArtifactType, ApprovalStatus).
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class ApplicationStatus(str, Enum):
    """
    The lifecycle state of a job application.

    Valid transitions (enforced by status_transitions.py at service layer):

        DRAFT            ──► APPLIED
        APPLIED          ──► SCREENING
        APPLIED          ──► REJECTED
        SCREENING        ──► INTERVIEW_SCHEDULED
        SCREENING        ──► REJECTED
        INTERVIEW_SCHEDULED ──► OFFER_RECEIVED
        INTERVIEW_SCHEDULED ──► REJECTED
        OFFER_RECEIVED   ──► ACCEPTED
        OFFER_RECEIVED   ──► REJECTED
        OFFER_RECEIVED   ──► NEGOTIATING
        NEGOTIATING      ──► ACCEPTED
        NEGOTIATING      ──► REJECTED
        ACCEPTED         ──► WITHDRAWN   (changed mind after accepting)
        Any status       ──► WITHDRAWN   (candidate withdraws application)

    Terminal states: ACCEPTED, REJECTED, WITHDRAWN
    """

    DRAFT = "draft"                             # Documents prepared, not yet submitted
    APPLIED = "applied"                         # Submitted to the company
    SCREENING = "screening"                     # Initial HR screening call
    INTERVIEW_SCHEDULED = "interview_scheduled" # Technical or final round interview
    OFFER_RECEIVED = "offer_received"           # Received an offer letter
    NEGOTIATING = "negotiating"                 # In salary / terms negotiation
    ACCEPTED = "accepted"                       # Offer accepted — terminal state
    REJECTED = "rejected"                       # Application rejected — terminal state
    WITHDRAWN = "withdrawn"                     # Candidate withdrew — terminal state


TERMINAL_STATUSES: frozenset[ApplicationStatus] = frozenset({
    ApplicationStatus.ACCEPTED,
    ApplicationStatus.REJECTED,
    ApplicationStatus.WITHDRAWN,
})

VALID_TRANSITIONS: dict[ApplicationStatus, set[ApplicationStatus]] = {
    ApplicationStatus.DRAFT: {ApplicationStatus.APPLIED, ApplicationStatus.WITHDRAWN},
    ApplicationStatus.APPLIED: {
        ApplicationStatus.SCREENING,
        ApplicationStatus.REJECTED,
        ApplicationStatus.WITHDRAWN,
    },
    ApplicationStatus.SCREENING: {
        ApplicationStatus.INTERVIEW_SCHEDULED,
        ApplicationStatus.REJECTED,
        ApplicationStatus.WITHDRAWN,
    },
    ApplicationStatus.INTERVIEW_SCHEDULED: {
        ApplicationStatus.OFFER_RECEIVED,
        ApplicationStatus.REJECTED,
        ApplicationStatus.WITHDRAWN,
    },
    ApplicationStatus.OFFER_RECEIVED: {
        ApplicationStatus.ACCEPTED,
        ApplicationStatus.REJECTED,
        ApplicationStatus.NEGOTIATING,
        ApplicationStatus.WITHDRAWN,
    },
    ApplicationStatus.NEGOTIATING: {
        ApplicationStatus.ACCEPTED,
        ApplicationStatus.REJECTED,
        ApplicationStatus.WITHDRAWN,
    },
    ApplicationStatus.ACCEPTED: {ApplicationStatus.WITHDRAWN},
    ApplicationStatus.REJECTED: set(),   # Terminal
    ApplicationStatus.WITHDRAWN: set(),  # Terminal
}


# ---------------------------------------------------------------------------
# Sub-models
# ---------------------------------------------------------------------------


class StatusHistoryEntry(BaseModel):
    """
    One recorded status transition in an application's history.
    Append-only: entries are never deleted or modified.
    """

    model_config = ConfigDict(strict=True)

    from_status: ApplicationStatus | None = Field(
        default=None,
        description="The previous status. None for the initial DRAFT entry.",
    )
    to_status: ApplicationStatus
    changed_at: datetime
    note: str | None = Field(
        default=None,
        max_length=500,
        description="Optional context note for this status change.",
    )


class ApplicationNote(BaseModel):
    """A free-text note attached to an application record."""

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^NOTE-\d{4}-\d{4}$")
    application_id: str
    content: str = Field(
        min_length=1,
        max_length=2000,
        description="Note content. Must NOT contain PII beyond what the user deliberately enters.",
    )
    created_at: datetime


class LinkedDocumentVersions(BaseModel):
    """
    The exact document versions submitted for a specific application.
    Once linked, these references are immutable.
    """

    model_config = ConfigDict(strict=True)

    resume_version_id: str | None = Field(
        default=None,
        description="FK → DocumentVersion.id for the resume. None if no resume submitted.",
    )
    resume_content_sha256: str | None = Field(
        default=None,
        pattern=r"^[a-f0-9]{64}$",
        description="Snapshot of the resume vault checksum at time of linking.",
    )
    cover_letter_version_id: str | None = Field(
        default=None,
        description="FK → DocumentVersion.id for the cover letter. None if no CL submitted.",
    )
    cover_letter_content_sha256: str | None = Field(
        default=None,
        pattern=r"^[a-f0-9]{64}$",
        description="Snapshot of the cover letter vault checksum at time of linking.",
    )

    @model_validator(mode="after")
    def at_least_one_document(self) -> "LinkedDocumentVersions":
        if self.resume_version_id is None and self.cover_letter_version_id is None:
            raise ValueError(
                "At least one document version (resume or cover letter) must be linked "
                "to an application record."
            )
        return self


# ---------------------------------------------------------------------------
# Primary model
# ---------------------------------------------------------------------------


class Application(BaseModel):
    """
    A complete job application record.

    Immutability contract:
        - job_description_sha256 preserves the exact JD content even if the
          JobDescription record is later modified in the database.
        - profile_revision is an integer snapshot; it does NOT follow future profile edits.
        - document_versions.resume_content_sha256 and cover_letter_content_sha256
          are verified against the vault on every read to detect tampering.
        - status_history is append-only: entries accumulate, never shrink.

    Profile drift detection:
        When profile_revision < current_profile_revision, the UI shows a banner:
        "Your profile has been updated since this application was created."
        This is an informational flag only — it does NOT auto-update the application.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^APP-\d{4}-\d{4}$")
    company_name: str = Field(min_length=1, max_length=300)
    role_title: str = Field(min_length=2, max_length=200)
    job_id: str = Field(description="FK → JobDescription.id")
    job_description_sha256: str = Field(
        pattern=r"^[a-f0-9]{64}$",
        description="Snapshot of the JD SHA-256 hash at application creation. Tamper evidence.",
    )
    profile_id: str = Field(description="FK → CareerProfile.id")
    profile_revision: int = Field(
        ge=1,
        description="The profile revision snapshot used for this application. Never auto-updated.",
    )
    document_versions: LinkedDocumentVersions
    match_result_id: str | None = Field(
        default=None,
        description="FK → MatchResult.id. The match report used to inform document generation.",
    )
    status: ApplicationStatus = ApplicationStatus.DRAFT
    status_history: list[StatusHistoryEntry] = Field(
        default_factory=list,
        description="Complete, append-only status change history.",
    )
    application_date: date | None = Field(
        default=None,
        description="Date the application was submitted. Set when status transitions to APPLIED.",
    )
    deadline_date: date | None = Field(
        default=None,
        description="Application deadline, if known.",
    )
    source_platform: str | None = Field(
        default=None,
        max_length=100,
        description="Where the job was found (e.g., 'LinkedIn', 'Company Website', 'Referral').",
    )
    notes: list[ApplicationNote] = Field(default_factory=list)
    created_at: datetime
    last_updated_at: datetime

    @model_validator(mode="after")
    def draft_has_no_application_date(self) -> "Application":
        if self.status == ApplicationStatus.DRAFT and self.application_date is not None:
            raise ValueError(
                "application_date must be None when status is DRAFT. "
                "It is set when the status transitions to APPLIED."
            )
        return self

    @model_validator(mode="after")
    def applied_has_application_date(self) -> "Application":
        non_draft = {s for s in ApplicationStatus if s != ApplicationStatus.DRAFT}
        if self.status in non_draft and self.application_date is None:
            # Warn but allow — user may have forgotten to record the date
            pass
        return self

    def can_transition_to(self, new_status: ApplicationStatus) -> bool:
        """Check if the current status allows transitioning to new_status."""
        return new_status in VALID_TRANSITIONS.get(self.status, set())

    @property
    def is_terminal(self) -> bool:
        return self.status in TERMINAL_STATUSES


class ApplicationStatusUpdate(BaseModel):
    """Payload for updating an application's status via CLI or API."""

    model_config = ConfigDict(strict=True)

    new_status: ApplicationStatus
    note: str | None = Field(default=None, max_length=500)
    application_date: date | None = Field(
        default=None,
        description="Provide when transitioning to APPLIED to record the submission date.",
    )

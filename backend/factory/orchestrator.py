"""
orchestrator.py — CVents.AI 4-Agent Factory Orchestrator
Manages FactorySession FSM transitions, SQLite + in-memory session persistence,
Agent-1 -> Agent-2 -> Agent-3 -> Agent-4 execution, and the < 90% ATS feedback
loop back to Agent-3 (guarded by max_loops).
"""

from __future__ import annotations

from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional

from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.factory.agent2_retriever import Agent2Retriever
from backend.factory.agent3_builder import Agent3DocxBuilder
from backend.factory.agent4_reviewer import Agent4AtsReviewer
from backend.factory.contracts import (
    AgentResult,
    FactorySession,
    FactoryState,
)
from backend.factory.ingest import Agent1Ingestor

logger = get_logger("cvents.factory.orchestrator")


class FactoryOrchestrator:
    """
    Stateful FSM orchestrator for the 4-agent resume factory pipeline.
    """

    def __init__(
        self,
        agent1: Optional[Agent1Ingestor] = None,
        agent2: Optional[Agent2Retriever] = None,
        agent3: Optional[Agent3DocxBuilder] = None,
        agent4: Optional[Agent4AtsReviewer] = None,
        output_dir: Optional[Path] = None,
        db_path: Optional[Path] = None,
        target_pages: int = 2,
    ) -> None:
        self.agent1 = agent1 or Agent1Ingestor()
        self.agent2 = agent2 or Agent2Retriever()
        self.agent3 = agent3 or Agent3DocxBuilder()
        self.agent4 = agent4 or Agent4AtsReviewer()
        self.output_dir = output_dir or Path("./output").resolve()
        self.target_pages = target_pages
        self._sessions: Dict[str, FactorySession] = {}

        resolved_db = db_path or Path(get_settings().db_path)
        self._db_path: Optional[Path] = resolved_db if str(resolved_db) != ":memory:" else None
        if self._db_path:
            self._init_db(self._db_path)

    @staticmethod
    def _init_db(db_path: Path) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(db_path)) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS factory_sessions (
                    session_id TEXT PRIMARY KEY,
                    state TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _save_session(self, session: FactorySession) -> None:
        self._sessions[session.session_id] = session
        if not self._db_path:
            return
        try:
            with sqlite3.connect(str(self._db_path)) as conn:
                conn.execute(
                    """
                    INSERT INTO factory_sessions (session_id, state, updated_at, payload_json)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(session_id) DO UPDATE SET
                        state = excluded.state,
                        updated_at = excluded.updated_at,
                        payload_json = excluded.payload_json
                    """,
                    (
                        session.session_id,
                        session.state.value,
                        session.updated_at,
                        session.model_dump_json(),
                    ),
                )
                conn.commit()
        except Exception as exc:
            logger.warning("factory_session_persist_failed", session_id=session.session_id, error=str(exc))

    def get_session(self, session_id: str) -> Optional[FactorySession]:
        if session_id in self._sessions:
            return self._sessions[session_id]
        if not self._db_path or not self._db_path.exists():
            return None
        try:
            with sqlite3.connect(str(self._db_path)) as conn:
                row = conn.execute(
                    "SELECT payload_json FROM factory_sessions WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                if row:
                    sess = FactorySession.model_validate_json(row[0])
                    self._sessions[session_id] = sess
                    return sess
        except Exception as exc:
            logger.warning("factory_session_load_failed", session_id=session_id, error=str(exc))
        return None

    def _run_downstream(self, session: FactorySession) -> AgentResult[FactorySession]:
        """Runs Agent-2 (if in RETRIEVING) -> Agent-3 -> Agent-4."""
        accumulated_warnings: List[str] = []

        if session.state == FactoryState.RETRIEVING:
            r2 = self.agent2.retrieve(session)
            accumulated_warnings.extend(r2.warnings)
            self._save_session(session)
            if not r2.ok:
                return r2

        if session.state == FactoryState.BUILDING_DOCX:
            r3 = self.agent3.build(session, output_dir=self.output_dir, target_pages=self.target_pages)
            accumulated_warnings.extend(r3.warnings)
            self._save_session(session)
            if not r3.ok:
                return r3

        if session.state == FactoryState.SCORING_ATS:
            r4 = self.agent4.review(session)
            accumulated_warnings.extend(r4.warnings)
            self._save_session(session)
            if r4.ok:
                return AgentResult.success(
                    session,
                    user_message=r4.user_message,
                    warnings=accumulated_warnings,
                )
            return r4

        self._save_session(session)
        return AgentResult.success(session, warnings=accumulated_warnings)

    async def start_ingest(
        self,
        raw_jd: str,
        source_filename: Optional[str] = None,
        include_cover_letter: bool = False,
    ) -> AgentResult[FactorySession]:
        """
        Entry point: runs Agent-1 (ingest.py). If no JD clarifications are needed,
        automatically proceeds through Agent-2 -> Agent-3 -> Agent-4.
        """
        session = FactorySession(include_cover_letter=include_cover_letter)
        r1 = await self.agent1.ingest(
            raw_jd=raw_jd,
            source_filename=source_filename,
            include_cover_letter=include_cover_letter,
            session=session,
        )
        self._save_session(session)
        if not r1.ok:
            return r1

        if session.state == FactoryState.AWAITING_JD_CLARIFICATION:
            return r1

        downstream = self._run_downstream(session)
        if downstream.ok:
            combined_warnings = list(dict.fromkeys(r1.warnings + downstream.warnings))
            return AgentResult.success(
                session,
                user_message=downstream.user_message,
                warnings=combined_warnings,
            )
        return downstream

    def submit_jd_clarification(
        self,
        session_id: str,
        answers: Dict[str, Any],
    ) -> AgentResult[FactorySession]:
        """
        Applies Agent-1 JD clarifications and continues to Agent-2 -> Agent-3 -> Agent-4.
        """
        session = self.get_session(session_id)
        if not session:
            return AgentResult.failure(
                error_code="SESSION_NOT_FOUND",
                user_message=f"Factory session '{session_id}' was not found.",
                recoverable=False,
            )

        r1 = self.agent1.apply_clarifications(session, answers)
        self._save_session(session)
        if not r1.ok:
            return r1

        return self._run_downstream(session)

    def submit_ats_feedback(
        self,
        session_id: str,
        approved_skills: Optional[List[str]] = None,
        notes: Optional[Dict[str, str]] = None,
        pass_as_is: bool = False,
    ) -> AgentResult[FactorySession]:
        """
        Handles user response to Agent-4's < 90% personalized questions:
        - pass_as_is=True (or no updates) -> finalize as COMPLETED
        - approved updates & loop_count < max_loops -> loop back to Agent-3 + Agent-4
        """
        session = self.get_session(session_id)
        if not session:
            return AgentResult.failure(
                error_code="SESSION_NOT_FOUND",
                user_message=f"Factory session '{session_id}' was not found.",
                recoverable=False,
            )

        if session.state != FactoryState.AWAITING_ATS_FEEDBACK:
            return AgentResult.failure(
                error_code="INVALID_STATE",
                user_message=f"Session is in state '{session.state.value}', not AWAITING_ATS_FEEDBACK.",
                recoverable=False,
            )

        clean_skills = [s.strip() for s in (approved_skills or []) if s and s.strip()]
        clean_notes = {k: v.strip() for k, v in (notes or {}).items() if v and v.strip()}

        if pass_as_is or (not clean_skills and not clean_notes) or session.loop_count >= session.max_loops:
            session.clarification_questions = []
            session.transition_to(FactoryState.COMPLETED)
            self._save_session(session)
            return AgentResult.success(
                session,
                user_message="Resume finalized as-is with ATS gap report.",
            )

        session.loop_count += 1
        session.user_approved_skills = list(dict.fromkeys(session.user_approved_skills + clean_skills))
        session.user_notes.update(clean_notes)
        session.clarification_questions = []
        session.transition_to(FactoryState.BUILDING_DOCX)
        self._save_session(session)

        return self._run_downstream(session)

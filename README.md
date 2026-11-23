# CVents.AI (Curriculum Vitae Agents)
## Local-First Career Intelligence & Event-Driven Resume Agents

> **One verified career knowledge base as the single source of truth.**  
> Every generated document is a tailored view of reality — never an invented source of facts.

---

## 🌟 Overview

**CVents.AI** is a local-first, privacy-preserving career intelligence agent designed for engineers, students, and professionals. It ingests unstructured career evidence (resumes, project reports, transcripts, research papers, certificates), structures them into a cryptographic, verifiable evidence graph, and matches them honestly against target job descriptions.

### The 4 Core Principles
1. **Single Source of Verifiable Truth (SSVT):** Every skill, metric, and bullet point links deterministically to an `EvidenceID` with a cryptographic hash.
2. **Deterministic-First, LLM-Second:** State transitions, BM25 keyword matching, and ATS linter rules are 100% deterministic code. Local SLMs are used strictly for styling and synthesis.
3. **Air-Gapped Privacy:** Zero telemetry, zero cloud API dependencies. Binds strictly to `127.0.0.1` and runs fully offline via local Ollama inference.
4. **Multi-Tier Guardrails:** Pre-flight prompt injection defense, in-flight GBNF grammar constraints, and post-flight Natural Language Inference (NLI) claim verification ($P_{\text{entail}} \ge 0.85$).

---

## 📂 Repository Structure

```text
cvents-ai/
├── backend/
│   ├── core/                  # Deterministic DAG State Machine & transition rules
│   │   ├── state_machine.py   # 14 lifecycle states, retry ceilings & rollback
│   │   └── __init__.py
│   ├── database/              # SQLite 3.50+ persistence & FTS5 full-text search
│   │   ├── schema.sql         # Production DDL (12 tables + FTS5 + sync triggers)
│   │   ├── seed_test_data.sql # Deterministic test fixtures
│   │   ├── verify_ddl.py      # Automated referential integrity verification
│   │   └── migrations/        # Versioned SQL migrations (001_initial.sql)
│   └── schemas/               # Pydantic v2 data contracts (strict mode)
│       ├── evidence.py        # EvidenceNode & VerificationStatus
│       ├── profile.py         # CareerProfile & entity models
│       ├── jobs.py            # JobDescription & MatchResult
│       ├── generation.py      # BulletPoint, ResumePayload, DocumentVersion
│       ├── application.py     # Application tracking & status transitions
│       ├── events.py          # WebSocket workflow event schemas (PII-safe)
│       └── guardrails.py      # STRIDE defenses, NLI entailment, ATS linter
├── docs/
│   ├── scope.md               # MVP perimeter definition & feature registry
│   ├── user_stories.md        # 7 core workflows in Gherkin Given/When/Then format
│   ├── state_machine.md       # Visual Mermaid state-chart & HITL protocols
│   ├── threat_model.md        # Formal STRIDE security audit & trust boundaries
│   ├── security_checklist.md  # Phase-by-phase security gate audit criteria
│   └── wireframes/            # Interactive HTML gallery & SVG vector wireframes
│       ├── index.html         # Interactive visual mockup viewer
│       ├── overview_dashboard.svg
│       ├── profile_review_queue.svg (HITL Gate 1)
│       ├── job_match_report.svg
│       ├── resume_studio_approval.svg (HITL Gate 2)
│       └── dag_workspace.svg (React Flow 2D DAG)
├── tests/
│   └── test_state_machine.py  # Unit test suite for state engine
├── CareerForge_AI_Project_Blueprint.md # Master Architecture Blueprint
├── CareerForge_AI_Phase_Plan.md        # 9-Phase Granular Execution Roadmap
└── .gitignore
```

---

## 🚀 Quickstart & Verification

### 1. Verify Database Integrity & FTS5 Triggers
```powershell
python backend/database/verify_ddl.py
```

### 2. Run Workflow State Machine Unit Tests
```powershell
python tests/test_state_machine.py
```

### 3. View UI Wireframes
Open `docs/wireframes/index.html` in any web browser to view the interactive vector wireframes gallery.

---

## 🛡️ Security & Privacy Architecture
* **STRIDE Threat Modeling:** Fully documented across 3 trust boundaries in [`docs/threat_model.md`](docs/threat_model.md).
* **Zero Telemetry:** Strictly runs on `127.0.0.1` via local models (Mistral / Phi-4-Mini via Ollama).
* **Cryptographic Vault:** Artifacts sealed with SHA-256 hashes to guarantee historical non-repudiation.

---

## 📜 License
MIT License. Built for local, private, verifiable career intelligence.

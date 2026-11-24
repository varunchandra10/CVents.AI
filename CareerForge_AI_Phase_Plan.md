# CareerForge AI — Phase-Wise Implementation Plan
## Detailed Engineering Execution Roadmap

**Document Purpose:** Granular, actionable subplans for each development phase — covering tasks, file deliverables, acceptance tests, tools, and implementation notes.  
**Project Vision:** A local, private, installable agentic system that transforms a developer's real project portfolio (stored as `projects/*.md` and `about_me.md`) into ATS-friendly, deeply technical, natural non-AI written resumes and cover letters for any target Job Description (JD).  
**User Experience:** A **gamified pixelated Agent Factory** where a pixel mascot collects the user's target JD and runs it into agent workstations (Vault Reader, JD Analyzer, Matcher, Resume Forge) that animate in real time, accompanied by an **interactive in-app terminal drawer `[>_]`** to run commands and install tools directly inside the UI.  
**Total Phases:** 9 (Phase 0 → Phase 8)  
**Current Status:** Phase 0 & Phase 1 Complete (Merged to `main`). Phase 2 Active on `feat/phase-2-local` (84 tests passing).

> [!IMPORTANT]
> Build sequentially. Each phase has a hard **acceptance gate** — only proceed to the next phase when every acceptance criterion is verified. Never start the next phase without the previous gate passing. All operations run 100% locally on `127.0.0.1` with zero data leakage.

> [!TIP]
> The candidate portfolio lives in human-readable Markdown (`projects/*.md` and `about_me.md`). The agents extract, match, and synthesize facts directly from these source files without requiring painful manual database entry.

---

## Phase Map Overview

```text
Phase 0  ─── Architecture, Formal Schemas & Security Contracts  [100% COMPLETE]
Phase 1  ─── Local Monolith Core, FastAPI, Ollama & Tauri Shell [100% COMPLETE]
Phase 2  ─── Ingestion Armor, Guardrails & Markdown Store       [100% COMPLETE — 102 Tests Pass]
Phase 3  ─── Job Intelligence & Evidence Matching Engine        [100% COMPLETE — 115 Tests Pass]
Phase 4  ─── Non-AI Technical Resume & Cover Letter Generator  [NEXT — Action-Context-Result + Anti-Trope]
Phase 5  ─── Post-Flight Guardrails & ATS Linter                [NLI Entailment + ATS Verification]
Phase 6  ─── Gamified Pixelated Agent Factory & Terminal UI    [Pixel Mascot + Factory + Terminal Drawer]
Phase 7  ─── Application Tracker & Export Hub                  [Version Vault + Application Diff]
Phase 8  ─── Evals, Windows MSI Packaging & Release            [Golden Benchmark + Offline Installer]
```

---

## Phase 0 — Architecture, Formal Schemas & Security Contracts
**Status:** `100% COMPLETE` (Merged to `main`)

**Goal:** Author every design artifact, Pydantic v2 contract, SQLite DDL schema, DAG state machine, and threat model before writing application code.

### 0.1 — Product Scope & Workflow Boundaries
- Defined core MVP perimeter: Local Ollama inference, markdown project knowledge base, non-AI ATS resume & cover letter generation, gamified pixelated factory frontend, in-app terminal drawer, installable Tauri v2 desktop shell.
- User stories documented for all core workflows.

### 0.2 — Pydantic v2 Data Contracts
- Strict Pydantic models in `backend/schemas/`:
  - `source_documents.py`, `evidence.py`, `profile.py`, `jobs.py`, `generation.py`, `application.py`, `events.py`, `guardrails.py`.
- Strict typing and exhaustive enums (`VerificationStatus`, `WorkflowState`, `ArtifactType`, `ApplicationStatus`).

### 0.3 — SQLite DDL Schema & Migrations
- Normalized relational schema in `backend/database/schema.sql`:
  - 12 tables + FTS5 full-text virtual tables + `sqlite-vec` vector embeddings.
  - Foreign key cascades, constraints, and audit logging.

### 0.4 — Workflow Event Schema & State Machine
- `backend/core/state_machine.py` implements complete state transition table with `TransitionError` handling and typed `WorkflowEvent` emission.

### 0.5 — Threat Model & Security Checklist
- Full STRIDE threat model audit covering indirect prompt injection, PII exfiltration, path traversal, decompression bombs, and active content execution.

---

## Phase 1 — Local Monolith Core & Subprocess Infrastructure
**Status:** `100% COMPLETE` (Merged to `main`, commit `61dcb0d`)

**Goal:** Stand up the local runtime stack on `127.0.0.1`: FastAPI backend, Ollama client with GBNF grammar enforcement, SQLite WAL connection factory, WebSocket telemetry, and Tauri v2 desktop shell with zero-orphan process termination.

### 1.1 — Python Bootstrap & Config
- Structured logging with JSON format and automatic PII masking.
- `Settings` in `backend/core/config.py` bound strictly to `127.0.0.1`.
- Typed custom exception hierarchy in `backend/core/exceptions.py`.

### 1.2 — SQLite Connection & Migration Engine
- WAL mode, `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 5000`.
- Safe migration runner and deterministic seed data fixtures.

### 1.3 — Ollama LLM Client with GBNF Grammar
- `backend/llm/client.py` and `backend/llm/grammar.py`.
- Enforces strict JSON output schema at the `llama.cpp` sampler level to eliminate JSON parsing errors on local models.
- 45-second circuit breaker and timeout handling.

### 1.4 — FastAPI Factory, WebSocket Event Bus & Health Checks
- Secure session token auth middleware for Tauri IPC loopback protection.
- `GET /health` diagnostic route checking DB, Ollama, and disk status.
- `WS /ws/workflow/{run_id}` streaming real-time workflow events.

### 1.5 — Tauri v2 Desktop Shell & Sidecar Watchdog
- `desktop/src-tauri/`: Rust desktop shell with sidecar process manager.
- Zero-orphan lifecycle: spawning FastAPI on startup and terminating cleanly on app close.

---

## Phase 2 — Ingestion Armor, Guardrails & Markdown Knowledge Base
**Status:** `100% COMPLETE` on `feat/phase-2-local` (102 unit & integration tests passing)

**Goal:** Accept developer documents (Markdown project files, `about_me.md`, PDFs, DOCX), sanitize them against hostile inputs, extract structured facts into `EvidenceNode` records, deduplicate skills, and expose human-in-the-loop review.

### 2.1 — File Ingestion Armor (`COMPLETE`)
- Magic byte signature verification rejecting disguised files (e.g. ZIP disguised as PDF).
- Decompression bomb guard (max depth, ratio, uncompressed size limits).
- PyMuPDF JavaScript active content detector rejecting `/JavaScript` and `/JS` stream entries.
- Path traversal guard using strict `Path.resolve()` verification.
- SHA-256 fingerprinting to reject duplicate uploads instantly.
- **Files:** `backend/ingestion/armor.py`, `magic_bytes.py`, `decompression.py`.

### 2.2 — Indirect Prompt Injection Scrubber (`COMPLETE`)
- Regex heuristic filter loaded from versioned `config/injection_patterns.yml`.
- XML instruction boundary isolation wrapping all untrusted text in `<untrusted_input>`.
- Canary token lifecycle (UUID generation, output inspection, canary leak detection).
- **Files:** `backend/ingestion/injection_scrubber.py`.

### 2.3 — PII Detection & Redaction Engine (`COMPLETE`)
- Offline Presidio & regex scrubbers for phone numbers, Aadhaar, PAN, SSN, street addresses, and emails.
- Source Vault immutability: original files remain untouched; redaction only applies to LLM context.
- Anonymized mode toggle in settings.
- **Files:** `backend/ingestion/pii_scrubber.py`.

### 2.4 — Markdown Project & Profile Store (`COMPLETE`)
- Direct loader and parser for the user's local `projects/*.md` folder and `about_me.md`.
- Parses frontmatter/metadata and Markdown sections:
  - Project title, role, date range, tech stack, architecture overview, key technical decisions, and measurable results.
  - Candidate background, education, contact info, core strengths from `about_me.md`.
- Ingests Markdown files directly into the Evidence Graph without requiring complex UI manual entry.
- Watches local directory for changes so updating a markdown file updates candidate evidence.
- **Files:**
  - `backend/ingestion/markdown_store.py` — `MarkdownProjectStore.load_all(projects_dir, about_me_path)`
  - `backend/api/routes/vault.py` — Endpoints to inspect, sync, and reload markdown files.

### 2.5 — LLM-Powered Structured Fact Extraction (`COMPLETE`)
- Semantic document chunker segmenting text into typed sections (Skills, Experience, Projects, Education).
- Jinja2 extraction prompts with GBNF grammar constraints returning validated `EvidenceNode`s.
- Automatic detection of suspicious/unverified metrics flagged as `NEEDS_REVIEW`.
- **Files:** `backend/ingestion/chunker.py`, `backend/ingestion/fact_extractor.py`, `backend/ingestion/prompts/`.

### 2.6 — Profile Curator: Deduplication & Conflict Detection (`COMPLETE`)
- Canonical skills dictionary (`backend/profile/resources/canonical_skills.json`).
- `SkillNormalizer` mapping skill variants (e.g. "Python 3.9" → "Python").
- `DateConflictDetector` identifying conflicting graduation years or employment timelines.
- `ProfileCurator` deduplicating skills and merging multiple supporting `EvidenceNode` IDs.
- **Files:** `backend/profile/curator.py`, `normalizer.py`, `conflict_detector.py`.

### 2.7 — HITL Checkpoint 1 & Profile Review API (`COMPLETE`)
- Endpoints for human-in-the-loop review of extracted evidence:
  - `GET /profile/review/pending` — fetch items needing review with source excerpt and page/file reference.
  - `POST /profile/review/{evidence_id}/confirm` — mark verified by user.
  - `POST /profile/review/{evidence_id}/reject` — mark rejected.
- Audit logging of all user decisions in `agent_telemetry_logs` without leaking raw text.
- **Files:** `backend/api/routes/profile_review.py`.

**Acceptance Gate Phase 2:**
- [x] Hostile PDF with JavaScript rejected with `active_content_detected`.
- [x] Prompt injection attempts caught by scrubber.
- [x] PII redacted from LLM context while source files remain immutable.
- [x] Markdown projects and `about_me.md` cleanly parsed into structured evidence.
- [x] Conflicting claims flagged as `NEEDS_REVIEW` and resolved via review API.
- [x] 100% of Phase 2 tests pass.

---

## Phase 3 — Job Intelligence & Evidence Matching Engine
**Status:** `100% COMPLETE` on `feat/phase-3-local` (115 unit & integration tests passing)

**Goal:** Ingest a target Job Description (text or file), extract required skills and seniority level, and intelligently match them against real project evidence from the user's Markdown vault while strictly preventing hallucinations.

### 3.1 — Job Description Analyzer (`COMPLETE`)
- Accepts raw text pasted into UI or file upload (PDF/TXT/MD).
- LLM extraction prompt with GBNF grammar extracts:
  - Job title, company name, domain.
  - Seniority level (Junior, Mid, Senior, Lead/Staff).
  - Required hard technical skills (languages, frameworks, databases, cloud, tools).
  - Preferred/nice-to-have skills.
  - Core engineering responsibilities.
- **Files:**
  - `backend/intelligence/jd_analyzer.py`
  - `backend/intelligence/prompts/analyze_jd.j2`
  - `backend/api/routes/jobs.py`

### 3.2 — Evidence Matching Engine (Fact Grounding) (`COMPLETE`)
- Matches target JD requirements against candidate's real project evidence:
  - **Direct Match:** Exact or canonical skill match backed by `EvidenceNode` from `projects/*.md`.
  - **Transferable / Partial Match:** Related technology demonstrated in a project (e.g. FastAPI $\leftrightarrow$ Flask, PostgreSQL $\leftrightarrow$ MySQL).
  - **Skill Gap:** Requirement not present in the user's project files.
- Generates a structured `MatchReport` detailing match score, matched evidence IDs, and specific skill gaps.
- **Files:**
  - `backend/intelligence/matcher.py`
  - `backend/intelligence/gap_detector.py`

### 3.3 — Anti-Hallucination Gap Guardrail (`COMPLETE`)
- Strictly guarantees that missing skills classified as `GAP` can NEVER be fabricated or hallucinated during resume generation.
- Generates truthful, non-defensive framing suggestions (e.g., highlighting deep proficiency in adjacent systems) rather than faking knowledge.
- **Files:**
  - `backend/intelligence/gap_guard.py`

**Acceptance Gate Phase 3:**
- [x] A JD requiring "Rust" when projects only show "Python/Go" correctly marks Rust as a `GAP`.
- [x] A JD requiring "Docker" when a project explicitly notes Docker containerization returns a `DIRECT_MATCH` linking the exact project file and line excerpt.
- [x] All match results are serializable to `MatchResult` Pydantic models.
- [x] 100% of Phase 3 tests pass (115 tests passing repository-wide).

---

## Phase 4 — Non-AI Technical Resume & Cover Letter Generation Engine
**Status:** `COMPLETE` on `feat/phase-4-Non-AI` (141 unit & integration tests passing)

**Goal:** Generate deeply technical, ATS-optimized, natural human-sounding resumes and cover letters strictly grounded in candidate project evidence.

### 4.1 — Technical Action-Context-Result Resume Bullet Generator (`COMPLETE`)
- Generates resume bullets following the high-impact engineering formula:
  $$\text{Strong Technical Action Verb} + \text{Technical System Context / Architecture} + \text{Quantified Result / Engineering Tradeoff}$$
- Every bullet must link to a real `evidence_id` from the user's project files.
- Rejects generic fluff (e.g., *"Assisted team with development"*).
- Focuses on concrete technical realities: concurrency models, schema designs, latency improvements, memory footprints, API designs.
- **Files:**
  - `backend/generation/resume_generator.py`
  - `backend/generation/prompts/draft_technical_bullet.j2`

### 4.2 — Anti-AI Tone & Trope Scrubber (The "Non-AI" Guardrail) (`COMPLETE`)
- Enforces strict stylistic rules that ban robotic AI language:
  - Banned words/phrases: *"spearheaded"*, *"synergy"*, *"testament to"*, *"pivotal role"*, *"results-driven professional"*, *"passionate about"*, *"delve"*, *"leverage"*.
  - Bans repetitive sentence structures (e.g. 5 bullets in a row starting with *"Spearheaded the..."*).
  - Enforces authentic engineering tone: sounds like a competent engineer explaining real systems they built.
- Automated linter checks generated text against `config/banned_ai_tropes.yml`.
- **Files:**
  - `backend/generation/anti_ai_linter.py`
  - `config/banned_ai_tropes.yml`

### 4.3 — Tailored Technical Cover Letter Generator (`COMPLETE`)
- Crafts a focused, 3-to-4 paragraph technical cover letter:
  - **Opening:** Specific hook connecting the candidate's engineering background to the company's technical mission.
  - **Body Paragraph 1:** Deep dive into the most relevant project from `projects/*.md` showing how architectural choices directly solve the company's challenges.
  - **Body Paragraph 2:** Secondary evidence highlighting adaptability, technical depth, and collaborative engineering.
  - **Close:** Confident, grounded call to action.
- Zero boilerplate filler; 100% grounded in factual project work.
- **Files:**
  - `backend/generation/cover_letter_generator.py`
  - `backend/generation/prompts/draft_cover_letter.j2`

### 4.4 — ATS-Friendly Multi-Format Exporter (`COMPLETE`)
- Produces clean, ATS-parseable outputs:
  1. **Clean Markdown:** Raw text format, pristine readability.
  2. **Typst PDF:** Compiles to professional 1-page PDF using Typst CLI binary (no tabular traps, standard single-column text stream).
  3. **DOCX / Plain Text Fallback:** Clean standard headings without complex multi-column tables that break ATS parsers.
- **Files:**
  - `backend/generation/typst_renderer.py`
  - `backend/generation/docx_renderer.py`
  - `backend/generation/templates/`

**Acceptance Gate Phase 4:**
- [x] Generated resume passes anti-AI linter with 0 banned tropes.
- [x] Every single bullet point includes a valid `evidence_id` tracing back to `projects/*.md`.
- [x] Typst compiler produces an ATS-grade single-column PDF in under 500ms.
- [x] 100% of text in compiled PDF is extractable via standard text extractors (`pymupdf`).
- [x] 100% of Phase 4 tests pass (141 tests passing repository-wide).

---

## Phase 5 — Post-Flight Guardrails & ATS Validation
**Status:** `COMPLETE` on `feat/phase-5-local` (149 unit & integration tests passing)

**Goal:** Verify generated documents before presenting them to the user. Ensure 100% factual entailment and ATS compliance.

### 5.1 — NLI Fact Entailment Checker (`COMPLETE`)
- Local ONNX cross-encoder (`cross-encoder/nli-MiniLM2-L6-H768`) running on CPU.
- Evaluates every generated claim against its linked evidence excerpt:
  - If $P(\text{entailment}) \ge 0.85$, claim is verified.
  - If $P(\text{entailment}) < 0.85$, claim is flagged as potentially hallucinated and sent to review.
- **Files:** `backend/guardrails/nli_checker.py`.

### 5.2 — ATS Compliance & Format Linter (`COMPLETE`)
- Validates the generated document against ATS standard rules:
  - Standard section headers: `Education`, `Technical Skills`, `Projects`, `Experience`.
  - No tables, multi-column layouts, or non-standard glyphs in text stream.
  - Mandatory keyword coverage from target JD.
  - File size under 2MB.
- **Files:** `backend/guardrails/ats_linter.py`.

**Acceptance Gate Phase 5:**
- [x] Zero hallucinated claims pass NLI verification.
- [x] ATS score report generated with itemized checklist.
- [x] 100% of Phase 5 tests pass (149 tests passing repository-wide).

---

## Phase 6 — Gamified Pixelated Agent Factory UI & In-App Terminal
**Status:** `COMPLETE` on `feat/phase-6-gamified-ui` (153 unit & integration tests passing, frontend builds cleanly)

**Goal:** Build a delightful, gamified pixelated interface where agents work visibly in real time, accompanied by an interactive in-app terminal drawer for running commands.

### 6.1 — Gamified Pixel Mascot & Agent Factory Canvas (`COMPLETE`)
- **Design Philosophy:** Fun, retro pixel-art aesthetic (16-bit / voxel vibe) rather than a boring corporate SaaS dashboard.
- **The Mascot Workflow:**
  1. The user pastes or drags a target Job Description into the input box.
  2. A small animated pixel mascot (e.g. a cute robotic engineer or pixel runner) collects the JD clipboard.
  3. The mascot walks across the screen into the **Agent Factory**.
  4. Workstations inside the factory light up with pixel animations as agents execute each stage.
- **Agent Workstations:**
  - 📂 **Workstation 1: Vault Reader** — Scans local `projects/*.md` and `about_me.md` (animated filing cabinets / bookshelf).
  - 🔍 **Workstation 2: JD Analyzer** — Deconstructs job requirements (animated magnifying glass / radar screen).
  - ⚙️ **Workstation 3: Matcher & Curator** — Connects project evidence to JD requirements (animated gears / connection lines).
  - 🔨 **Workstation 4: Resume & Letter Forge** — Crafts ATS bullets and cover letter (animated anvil / printing press with spark particles).
  - 🛡️ **Workstation 5: Quality & ATS Inspector** — Runs anti-AI tropes linter and NLI entailment check (animated security scanner with green/red lights).
- Real-time animation states driven directly by backend WebSocket events (`WS /ws/workflow/{run_id}`).
- **Files:**
  - `desktop/src/features/factory/AgentFactoryCanvas.tsx`
  - `desktop/src/features/factory/PixelMascot.tsx`
  - `desktop/src/features/factory/Workstation.tsx`
  - `desktop/src/features/factory/animations/`
  - `desktop/src/features/factory/sprites/`

### 6.2 — Interactive In-App Terminal Drawer `[>_]` (`COMPLETE`)
- **Concept:** An embedded, slide-out terminal drawer toggled via a terminal icon `[>_]` in the top/bottom navigation bar.
- Allows the user to:
  - Run terminal commands locally inside the project environment.
  - Install dependencies (e.g. `pip install ...` or `npm ...`).
  - Run `ollama list`, `ollama pull <model>`, or test model connectivity.
  - Run `careerforge status`, `careerforge doctor`, or run tests directly within the UI.
- Powered by `xterm.js` in React connected to a local backend terminal WebSocket (`WS /ws/terminal`).
- Supports standard terminal keybindings, scrolling, and theme matching the retro aesthetic.
- **Files:**
  - `desktop/src/features/terminal/TerminalDrawer.tsx`
  - `desktop/src/features/terminal/TerminalIcon.tsx`
  - `backend/api/routes/terminal.py` — WebSocket PTY handler for local shell execution.

### 6.3 — Live Generation Showcase & Human Review Panel (`COMPLETE`)
- Split-screen preview showing:
  - Formatted Resume (Markdown preview & Typst PDF viewer).
  - Tailored Cover Letter.
  - Evidence Inspector: Hovering any bullet point highlights the exact project file (`projects/my_project.md`) and evidence excerpt that generated it.
  - One-click copy, download PDF, download DOCX, and export Markdown.
- **Files:**
  - `desktop/src/features/preview/ResumePreview.tsx`
  - `desktop/src/features/preview/CoverLetterPreview.tsx`
  - `desktop/src/features/preview/EvidenceInspector.tsx`
  - `desktop/src/features/preview/GenerationShowcase.tsx`
  - `backend/api/routes/generation.py`

**Acceptance Gate Phase 6:**
- [x] Submitting a JD triggers the pixel mascot walking animation into the Agent Factory.
- [x] Workstations visually transition between `IDLE`, `WORKING`, `COMPLETED`, and `ERROR` matching backend WebSocket state.
- [x] Clicking the terminal icon `[>_]` slides out the terminal drawer; typing commands (e.g. `python --version` or `ollama list`) executes and renders output in real time.
- [x] Generated documents display in the preview with full evidence traceability.
- [x] 100% of Phase 6 tests pass (153 unit & integration tests repository-wide).

---

## Phase 7 — Application Tracker & Project Knowledge Hub
**Goal:** Track applications over time, manage versioned resumes/cover letters, and provide an interactive editor for `projects/*.md`.

### 7.1 — Application Management & Version Vault
- Stores past job applications with links to:
  - Target JD, match score, tailored resume version, and cover letter.
  - Application status: `Draft`, `Applied`, `Interview`, `Offer`, `Archived`.
- SHA-256 checksum verification ensures no generated documents drift.
- **Files:** `backend/applications/manager.py`, `backend/applications/vault.py`.

### 7.2 — Project Markdown Editor / Sync
- A simple built-in viewer and editor for the user's `projects/*.md` files.
- Allows adding a new project or updating metrics directly from the UI without leaving the app.
- Auto-syncs updates into the Evidence Graph.
- **Files:** `desktop/src/features/projects/ProjectHub.tsx`.

---

## Phase 8 — Offline Verification, Desktop Packaging & Installer Release
**Goal:** Run comprehensive evaluation benchmarks, package the app into an installable Windows desktop application (Tauri v2 MSI installer), and verify 100% offline air-gapped performance.

### 8.1 — Evaluation Benchmark Suite
- Golden dataset of 10 synthetic projects and 10 real-world engineering JDs.
- Benchmark targets:
  - **Fact Groundedness:** 100% (zero hallucinated claims).
  - **Anti-AI Trope Compliance:** 100% (zero banned tropes).
  - **ATS Extractability:** 100% text recovery.
  - **Generation Speed:** End-to-end under 60 seconds on standard consumer hardware.
- **Files:** `eval/harness.py`, `eval/golden_dataset/`.

### 8.2 — Tauri v2 Installer & One-Click Distribution
- Bundles Python backend with PyInstaller into a standalone local sidecar executable.
- Packages React frontend and Rust shell into a native Windows `.msi` or setup `.exe`.
- First-launch wizard detects local Ollama, confirms model availability, and initializes the `projects/` directory.
- Other users can install and run the app out of the box.
- **Files:** `scripts/build_all.ps1`, `desktop/src-tauri/tauri.conf.json`.

### 8.3 — Full Air-Gapped Verification
- Execute complete workflow with network adapter disabled:
  - Load `projects/*.md` $\rightarrow$ Paste JD $\rightarrow$ Mascot runs $\rightarrow$ Agents forge resume & cover letter $\rightarrow$ Export PDF.
  - Zero external HTTP calls, zero telemetry leak.

---

## Quick Reference: User Directory Layout

When installed or cloned, the user's workspace is intuitive and clean:

```text
my_career_vault/
├── projects/                  # User puts their project markdown files here!
│   ├── distributed_kv_store.md
│   ├── ai_search_engine.md
│   └── high_frequency_trading.md
├── about_me.md                # User's background, education, contact info
├── exports/                   # Generated resumes and cover letters saved here
│   ├── resume_staff_engineer_google.pdf
│   └── cover_letter_google.pdf
└── data/                      # Local SQLite DB & cache (managed automatically)
```

---

## Acceptance Gates Summary Matrix

| Phase | Milestone Gate | Criteria to Proceed |
| :--- | :--- | :--- |
| **0** | Contracts & Architecture | `mypy --strict`, SQL DDL validated, state machine verified. |
| **1** | Core Monolith & Shell | `GET /health` returns 200, WebSocket pings, zero orphan sidecar. |
| **2** | Armor, Guardrails & Vault | Ingestion armor, injection scrubber, PII redaction, markdown store, 84+ tests pass. |
| **3** | Job Intelligence & Matching | JD analyzed, real project facts matched, skill gaps detected without hallucination. |
| **4** | Technical Resume & Letter | Action-Context-Result bullets, 0 banned tropes, 100% evidence-linked, Typst PDF. |
| **5** | Post-Flight Guardrails | NLI entailment $\ge 0.85$, ATS linter 100% compliant. |
| **6** | Pixel Factory & Terminal UI | Mascot collects JD, animated factory workstations, interactive terminal drawer works. |
| **7** | Tracker & Project Hub | Applications tracked, project markdown files editable and synced. |
| **8** | Offline Packaging & Release | 100% air-gapped test passes, Tauri v2 MSI installer built. |

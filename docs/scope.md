# CareerForge AI — Product Scope
## MVP Perimeter Definition (Phase 8 Release)

**Document Purpose:** Defines the firm boundary between what ships in the initial release (MVP) and what is explicitly deferred to post-launch iterations.  
**Decision Date:** 2026-11-23  
**Decision Owner:** Project Architect  
**Review Against:** `CareerForge_AI_Project_Blueprint.md` Sections 1–17

> [!IMPORTANT]
> This document is the single authority on what is in-scope for the MVP release (Phase 8 gate). If a feature is not listed under **In MVP**, it is deferred — no exceptions. This prevents scope creep from killing the project before it ships.

> [!NOTE]
> **UI Decision (Locked):** The MVP ships with the **2D React Flow DAG Workspace as the primary interface**. The 3D isometric pixel-art factory is built in Phase 6 but shipped as an **optional toggle** (off by default). Users who want it can enable it in Settings. This is a performance and development-velocity decision — 2D is accessible, zero-GPU, and fully functional from day one.

---

## Section 1 — Feature Scope Table

Each row is one discrete feature unit. Columns:
- **Feature** — The specific capability.
- **Status** — `IN MVP` or `DEFERRED`.
- **Phase** — Which development phase delivers it.
- **Why In / Why Deferred** — One-line rationale.

### 1.1 — Document Ingestion & Source Management

| Feature | Status | Phase | Rationale |
| :--- | :---: | :---: | :--- |
| Import PDF files | **IN MVP** | 2 | Core input format for resumes and reports |
| Import DOCX files | **IN MVP** | 2 | Most common editable resume format |
| Import Markdown and plain TXT files | **IN MVP** | 2 | Low complexity; covers notes and project writeups |
| OCR for scanned PDFs and images | **IN MVP** | 2 | Critical for scanned certificates and academic transcripts |
| Duplicate detection via SHA-256 fingerprint | **IN MVP** | 2 | Prevents double-ingesting the same file |
| Decompression bomb and magic-byte file armor | **IN MVP** | 2 | Security baseline — non-negotiable |
| Indirect prompt injection scrubber | **IN MVP** | 2 | Security baseline — non-negotiable |
| Offline PII detection and LLM-context redaction | **IN MVP** | 2 | Privacy baseline — non-negotiable |
| Import PPTX (PowerPoint slides) | DEFERRED | Post-launch | Low priority; format rarely used for career docs |
| Import images (JPG, PNG) as standalone source | DEFERRED | Post-launch | OCR path exists for scanned PDFs; standalone images are edge case |
| Cloud storage integration (Google Drive, OneDrive) | DEFERRED | Post-launch | Conflicts with local-only privacy principle; needs careful design |
| Batch folder import with progress queue | DEFERRED | Post-launch | MVP supports per-file import; batch is UX polish |

---

### 1.2 — Career Profile & Evidence Knowledge Base

| Feature | Status | Phase | Rationale |
| :--- | :---: | :---: | :--- |
| Structured extraction of Education, Skills, Projects, Experience, Research | **IN MVP** | 2 | Core value proposition |
| Evidence-to-claim linking (every fact has a source) | **IN MVP** | 2 | Non-negotiable per Core Axiom 1 |
| Human Review Queue (HITL Checkpoint 1) for uncertain facts | **IN MVP** | 2 | Non-negotiable; prevents silent hallucination acceptance |
| Profile revision history (each save = new revision) | **IN MVP** | 2 | Needed for Application Tracker version linking |
| Duplicate skill detection and canonical normalization | **IN MVP** | 2 | Prevents "Python" and "Python 3.9" as two separate skills |
| Conflict detection across documents (contradicting dates) | **IN MVP** | 2 | Critical data integrity check |
| Career objective and target role fields | **IN MVP** | 2 | Needed to personalize resume summary |
| Proficiency levels for skills (Beginner / Intermediate / Expert) | **IN MVP** | 2 | User-confirmed only; never LLM-inferred |
| Publication and research paper tracking | **IN MVP** | 2 | Explicitly in target user persona (students with research) |
| AI-suggested profile improvements ("You should add X") | DEFERRED | Post-launch | Requires a richer evaluation model; risk of hallucination |
| LinkedIn profile import via URL scraping | DEFERRED | Post-launch | Web scraping is brittle; privacy implications need design |
| GitHub project import via API | DEFERRED | Post-launch | Requires GitHub token management; deferred for simplicity |
| Multi-user / family account profiles | DEFERRED | Post-launch | MVP is single-user, single profile |
| Profile export to standardized formats (JSON-LD, Europass XML) | DEFERRED | Post-launch | Low user demand in MVP target market |

---

### 1.3 — Job Description Intelligence

| Feature | Status | Phase | Rationale |
| :--- | :---: | :---: | :--- |
| Import JD from PDF or DOCX file | **IN MVP** | 3 | Primary input method |
| Import JD from pasted plain text | **IN MVP** | 3 | Fastest user workflow |
| Structured extraction: title, company, mandatory skills, preferred skills, responsibilities | **IN MVP** | 3 | Core requirement for matching |
| Mandatory vs. preferred requirement classification | **IN MVP** | 3 | Critical; misclassifying these breaks match quality |
| ATS keyword extraction from JD | **IN MVP** | 3 | Needed for keyword coverage scoring in Phase 5 |
| Preservation of original JD text (immutable) | **IN MVP** | 3 | Needed for Application Tracker archival integrity |
| Import JD via live URL fetch | DEFERRED | Post-launch | Network access; anti-scraping CAPTCHAs on job boards |
| Job board browser extension (LinkedIn, Indeed) | DEFERRED | Post-launch | Requires separate extension project; major scope |
| Salary range extraction and benchmarking | DEFERRED | Post-launch | Out of scope for a document-generation product |
| Multi-JD batch analysis ("analyze 5 jobs at once") | DEFERRED | Post-launch | MVP: one job at a time is sufficient |

---

### 1.4 — Matching & Gap Analysis

| Feature | Status | Phase | Rationale |
| :--- | :---: | :---: | :--- |
| Hybrid BM25 + dense vector matching (RRF) | **IN MVP** | 3 | Core differentiator; exact keywords AND semantic recall |
| Match report: Direct Match / Partial Match / Gap classification | **IN MVP** | 3 | Primary user output for the match workflow |
| Evidence-linked matches (every match cites an EvidenceNode) | **IN MVP** | 3 | Non-negotiable; semantic similarity alone must not create a verified match |
| Gap analysis with LLM-generated explanation sentences | **IN MVP** | 3 | Helps user understand and address gaps |
| Mandatory gap never classified as a match under any condition | **IN MVP** | 3 | Hard rule, enforced by Hard Qualification Filter |
| Tailoring recommendation list per job | **IN MVP** | 3 | Actionable output from match report |
| Match score percentage (a single headline number) | DEFERRED | Post-launch | Oversimplifies nuance; risks being treated as "ATS score guarantee" |
| Multi-profile matching ("compare this job against 3 candidate profiles") | DEFERRED | Post-launch | Multi-user feature; deferred |
| Skills gap learning resource suggestions ("Take this course to close the gap") | DEFERRED | Post-launch | Requires curated external data; out of local-first scope |

---

### 1.5 — Resume & Cover Letter Generation

| Feature | Status | Phase | Rationale |
| :--- | :---: | :---: | :--- |
| Student Technical template (Typst) | **IN MVP** | 4 | Primary target user persona |
| Student Analytics template (Typst) | **IN MVP** | 4 | Secondary target user persona |
| Graduate General template (Typst) | **IN MVP** | 4 | Broader applicability |
| PDF export via Typst | **IN MVP** | 4 | Primary output format; ATS-clean |
| Editable DOCX export via python-docx | **IN MVP** | 4 | Needed for users who want to manually fine-tune |
| Evidence-grounded bullet generation (each bullet has evidence_id) | **IN MVP** | 4 | Non-negotiable per Core Axiom 1 |
| Factual claim NLI entailment gate (P ≥ 0.85 per claim) | **IN MVP** | 5 | Anti-hallucination mathematical gate |
| Human Approval Gate (HITL Checkpoint 2) before export | **IN MVP** | 4 | Non-negotiable; user must approve before marking document ready |
| Immutable version commit to vault after approval | **IN MVP** | 4 | Needed for Application Tracker integrity |
| Cover letter generation for target job | **IN MVP** | 4 | Core product promise |
| ATS linter (text extractability, section order, file size) | **IN MVP** | 5 | Structural quality gate |
| Template color theme customization | DEFERRED | Post-launch | Cosmetic; low priority vs. core functionality |
| Custom font upload | DEFERRED | Post-launch | Font licensing complexity; Typst has good built-in fonts |
| Interactive in-app resume editor (rich-text WYSIWYG) | DEFERRED | Post-launch | Large UI scope; DOCX export covers the editing need |
| "One-click Apply" resume auto-submit to job boards | DEFERRED | Post-launch | Requires account integration; major privacy and legal scope |
| Resume scoring and ranking against multiple JDs | DEFERRED | Post-launch | Multi-JD feature; deferred |

---

### 1.6 — LinkedIn & Portfolio Content

| Feature | Status | Phase | Rationale |
| :--- | :---: | :---: | :--- |
| LinkedIn Headline and About section generator | **IN MVP** | 7 | High user demand; straightforward generation task |
| LinkedIn Experience and Project descriptions | **IN MVP** | 7 | Extension of resume bullet generation |
| Portfolio introduction and project summaries | **IN MVP** | 7 | Core for student audience |
| Multi-audience drafts: recruiter vs. technical vs. research | **IN MVP** | 7 | Key product differentiator |
| Factual integrity check on all LinkedIn/Portfolio content | **IN MVP** | 7 | Same NLI guardrail applied to all generated text |
| Direct posting to LinkedIn via API | DEFERRED | Post-launch | Requires LinkedIn OAuth; network dependency; privacy implications |
| Personal portfolio website builder (HTML/CSS output) | DEFERRED | Post-launch | Large frontend generation scope; deferred to v2 |
| GitHub README generator from project profile | DEFERRED | Post-launch | Useful but non-core for the MVP target workflow |

---

### 1.7 — Application Tracking & Version History

| Feature | Status | Phase | Rationale |
| :--- | :---: | :---: | :--- |
| Create application record linking job + profile revision + doc versions | **IN MVP** | 7 | Core tracking capability |
| Application status lifecycle (Draft → Applied → Interview → Offer/Rejected) | **IN MVP** | 7 | Standard tracking workflow |
| Immutable artifact vault with SHA-256 tamper detection | **IN MVP** | 7 | Audit and integrity requirement |
| Side-by-side document version diff viewer | **IN MVP** | 7 | Needed to compare resume iterations |
| Application notes field | **IN MVP** | 7 | Minimal text note per application |
| Application search and filter | **IN MVP** | 7 | Needed once user has >5 applications |
| Interview preparation brief (AI-generated Q&A from job + profile) | DEFERRED | Post-launch | Useful, but a separate product feature |
| Email follow-up drafting | DEFERRED | Post-launch | Extends scope significantly; deferred |
| Calendar integration (interview schedule sync) | DEFERRED | Post-launch | Requires OS calendar API; deferred |
| Analytics dashboard (application funnel metrics, response rate) | DEFERRED | Post-launch | Needs data volume; not useful at <10 applications |

---

### 1.8 — Agent Workspace & UI

| Feature | Status | Phase | Rationale |
| :--- | :---: | :---: | :--- |
| 2D React Flow DAG Workspace (primary interface) | **IN MVP** | 6 | Accessible, zero-GPU, fully functional |
| Real-time WebSocket workflow event streaming to UI | **IN MVP** | 6 | Non-negotiable; UI must reflect actual backend state |
| Agent detail panels (click a node → see input/output/timing) | **IN MVP** | 6 | Transparency and debuggability |
| 3D isometric pixel-art voxel factory (optional toggle) | **IN MVP** | 6 | Built in Phase 6, shipped as off-by-default toggle |
| Embedded xterm.js command console | **IN MVP** | 6 | Core product promise (dual interface) |
| Tab completion and command history in terminal | **IN MVP** | 6 | Basic usability requirement |
| Workflow pause, resume, and cancel controls | **IN MVP** | 6 | Safety control for long-running LLM jobs |
| Reduced-motion OS preference respected | **IN MVP** | 6 | Accessibility baseline |
| Multi-language UI (i18n) | DEFERRED | Post-launch | Large localization effort; English only for MVP |
| Mobile-responsive layout | DEFERRED | Post-launch | Desktop-only application; Tauri does not target mobile |
| Plugin system for community templates | DEFERRED | Post-launch | Requires extension API design; v2 feature |

---

### 1.9 — Infrastructure & Operations

| Feature | Status | Phase | Rationale |
| :--- | :---: | :---: | :--- |
| Fully local execution (zero cloud, zero telemetry) | **IN MVP** | 1 | Core Axiom 4; non-negotiable |
| Air-gapped operation after initial model download | **IN MVP** | 8 | Verified in acceptance gate |
| Windows MSI installer (user-space, no admin elevation) | **IN MVP** | 8 | Required for distribution |
| `careerforge doctor` health check command | **IN MVP** | 1 | Quality-of-life and troubleshooting |
| Local backup and restore (export all data to zip) | **IN MVP** | 8 | User data safety |
| Explicit data deletion (wipe profile, wipe all) | **IN MVP** | 8 | Privacy right; must be user-controlled |
| Structured JSON logs (no PII, no document content) | **IN MVP** | 1 | Security and debuggability |
| Auto-update mechanism (checks for new version) | DEFERRED | Post-launch | Requires update server; network dependency |
| Multi-model task routing (different model per task type) | DEFERRED | Post-launch | Adds complexity; benchmark single model first |
| Linux and macOS support | DEFERRED | Post-launch | Tauri supports cross-platform but requires separate packaging and testing |
| REST API for third-party integrations | DEFERRED | Post-launch | Public API surface requires auth, versioning, rate-limiting design |

---

## Section 2 — Ambiguous Feature Boundaries (Resolved)

The following items had ambiguous scope in the Blueprint and are explicitly resolved here:

| Ambiguity | Resolution |
| :--- | :--- |
| "Semantic retrieval (optional)" in Evidence Matcher | **Resolved:** Dense vector retrieval IS included in MVP (Phase 3), implemented via Ollama embedding API + sqlite-vec. The "optional" label in the blueprint referred to whether it would be implemented at all — it is now a confirmed MVP feature. |
| "GPT-OSS 20B as experimental option" in model list | **Resolved:** GPT-OSS 20B is explicitly deferred. It exceeds the 8 GB VRAM budget in any practical quantization. MVP benchmarks only Mistral-3-8B and Phi-4-Mini at Q4_K_M. |
| "Match score percentage" in match report | **Resolved:** Deferred. A single percentage headline score risks being misunderstood as an "ATS guarantee". MVP shows categorized match/gap lists instead. |
| 3D workspace as primary vs. optional UI | **Resolved:** 2D React Flow DAG is the **primary interface** for MVP. 3D workspace is built in Phase 6 and shipped as an **off-by-default optional toggle** in Settings. |
| "LibreOffice headless or ReportLab" for PDF | **Resolved:** Typst is the PDF engine. LibreOffice is explicitly dropped. ReportLab is deferred as a fallback option only if Typst packaging proves intractable. |
| OCR support | **Resolved:** OCR is included in MVP (Phase 2) but as a **user-opt-in feature** in Settings (default: off). Reason: Tesseract adds ~50 MB to installer; most users won't need it. |

---

## Section 3 — Deferred Feature Registry

Features not in MVP, tracked here for post-launch planning:

| ID | Feature | Likely Release | Notes |
| :--- | :--- | :--- | :--- |
| DEF-001 | AI-suggested profile improvements | v1.1 | Requires evaluation model for safety |
| DEF-002 | LinkedIn profile import | v1.1 | Privacy design needed |
| DEF-003 | GitHub project import | v1.1 | Token management |
| DEF-004 | Live URL job description import | v1.1 | CAPTCHA and anti-scraping challenges |
| DEF-005 | Match score headline percentage | v1.2 | Needs better framing to avoid ATS score misconceptions |
| DEF-006 | Skills gap learning resource suggestions | v1.2 | Requires curated data source |
| DEF-007 | Resume WYSIWYG in-app editor | v1.2 | Large UI scope |
| DEF-008 | Direct LinkedIn posting | v2.0 | OAuth, network dependency |
| DEF-009 | Portfolio website HTML output | v2.0 | Full frontend generation scope |
| DEF-010 | Interview prep Q&A brief | v1.1 | Separate generation workflow |
| DEF-011 | Application analytics dashboard | v1.2 | Needs sufficient data volume |
| DEF-012 | Multi-model task routing | v1.1 | Benchmark single model first |
| DEF-013 | Linux and macOS support | v2.0 | Separate OS packaging and testing effort |
| DEF-014 | Auto-update mechanism | v1.1 | Requires update server infrastructure |
| DEF-015 | REST API for third-party integrations | v2.0 | Full API design and auth system |
| DEF-016 | PPTX import | v1.2 | Low priority format |
| DEF-017 | Cloud storage integration | v2.0 | Fundamental privacy architecture review required |
| DEF-018 | Custom font upload in templates | v1.1 | Font licensing review first |
| DEF-019 | Calendar integration | v1.2 | OS calendar API integration |
| DEF-020 | Plugin/extension system | v2.0 | Full extension API design |

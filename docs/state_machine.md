# CareerForge AI — Workflow State Machine Specification
## Deterministic DAG State Machine & Transition Rules

**Document Purpose:** Formal architectural specification and visual diagram of all workflow state transitions, Human-in-the-Loop (HITL) checkpoints, automated retry loops, and compensation rollbacks.  
**Implementation:** `backend/core/state_machine.py`  
**Test Suite:** `tests/test_state_machine.py`  
**Status:** Verified (Acceptance Gate 0.4)

---

## 1. Architectural Philosophy

In CareerForge AI, workflow orchestration is governed by a **Deterministic Directed Acyclic Graph (DAG) State-Chart**:
1. **Zero Autonomous Uncontrolled Loops:** Unlike naive LangChain or AutoGen agents where models loop dynamically and unpredictably, state transitions in CareerForge are **strictly typed, guarded, and deterministic**.
2. **Typed Contracts at Every Node:** Every node consumes a validated Pydantic model and outputs a validated Pydantic model.
3. **Bounded Re-drafting:** When post-flight validation fails (e.g. an unverified metric claim is detected), the engine allows at most **2 automated re-draft retries** with negative prompt constraints. If errors persist, the system deterministically escalates to the human user rather than looping indefinitely.
4. **Human-in-the-Loop (HITL) Supremacy:** Crucial lifecycle milestones (uncertain fact ratification, final document export) require explicit user authorization. No document can be approved by the AI alone.

---

## 2. Complete Workflow State Diagram

```mermaid
stateDiagram-v2
    [*] --> IDLE

    %% Ingestion Branch
    IDLE --> INGESTING: START_INGESTION
    INGESTING --> EXTRACTING: INGESTION_COMPLETED
    EXTRACTING --> CURATING: EXTRACTION_COMPLETED
    
    %% Curation & HITL Checkpoint 1
    CURATING --> AWAITING_REVIEW: CURATION_REQUIRES_REVIEW (Low conf / Date conflict)
    CURATING --> COMPLETED: CURATION_COMPLETED_CLEAN (All verified)
    AWAITING_REVIEW --> COMPLETED: REVIEW_CONFIRMED (User confirms in UI)

    %% Job Parsing Branch
    IDLE --> JOB_PARSING: START_JOB_PARSING
    JOB_PARSING --> COMPLETED: JOB_PARSED

    %% Matching Branch
    IDLE --> MATCHING: START_MATCHING
    MATCHING --> COMPLETED: MATCHING_COMPLETED

    %% Generation & Drafting Branch
    IDLE --> DRAFTING: START_DRAFTING
    DRAFTING --> VALIDATING: DRAFTING_COMPLETED

    %% Validation & Self-Healing Loop
    VALIDATING --> DRAFTING: VALIDATION_FAILED_RETRY (Retries < 2)
    VALIDATING --> AWAITING_APPROVAL: VALIDATION_FAILED_ESCALATE (Retries >= 2)
    VALIDATING --> AWAITING_APPROVAL: VALIDATION_PASSED (P_entail >= 0.85)

    %% HITL Checkpoint 2 (Document Sign-off)
    AWAITING_APPROVAL --> COMPILING: APPROVAL_GRANTED (User approves export)
    AWAITING_APPROVAL --> ROLLED_BACK: APPROVAL_REJECTED (User cancels)

    %% Compilation & Vault Commit
    COMPILING --> COMPLETED: COMPILATION_COMPLETED (SHA-256 committed)

    %% Universal Error & Cancel Handling
    INGESTING --> FAILED: FAIL
    EXTRACTING --> FAILED: FAIL
    CURATING --> FAILED: FAIL
    JOB_PARSING --> FAILED: FAIL
    MATCHING --> FAILED: FAIL
    DRAFTING --> FAILED: FAIL
    VALIDATING --> FAILED: FAIL
    COMPILING --> FAILED: FAIL

    FAILED --> ROLLED_BACK: ROLLBACK (Compensate DB writes)
    ROLLED_BACK --> IDLE: RESET
    COMPLETED --> IDLE: RESET
    CANCELLED --> IDLE: RESET
```

---

## 3. State Definitions & Node Responsibilities

| State Identifier | Category | Responsibilities & Guardrails | Permitted Next States |
| :--- | :--- | :--- | :--- |
| `IDLE` | Quiescent | Ready for new job request. No active LLM, CPU, or DB lock. | `INGESTING`, `JOB_PARSING`, `MATCHING`, `DRAFTING` |
| `INGESTING` | Processing | Validates file magic bytes, checks decompression bomb limits, strips active content, computes SHA-256. | `EXTRACTING`, `FAILED`, `CANCELLED` |
| `EXTRACTING` | Processing | Runs PyMuPDF/Docx parsers, applies OCR fallback if configured, runs chunked Pydantic fact extraction. | `CURATING`, `FAILED`, `CANCELLED` |
| `CURATING` | Processing | Deduplicates skills, normalizes canonical titles, detects cross-document date conflicts, links claims to `EvidenceNode`s. | `AWAITING_REVIEW`, `COMPLETED`, `FAILED` |
| `AWAITING_REVIEW` | **HITL Gate 1** | Halts execution. Surfaces uncertain facts ($P < 0.85$) or date conflicts to user in GUI/CLI review queue. | `COMPLETED`, `FAILED`, `CANCELLED` |
| `JOB_PARSING` | Processing | Sanitizes untrusted job description text, detects prompt injections, extracts mandatory and preferred specs. | `COMPLETED`, `FAILED`, `CANCELLED` |
| `MATCHING` | Processing | Runs hybrid BM25 + dense vector retrieval, computes Reciprocal Rank Fusion (RRF), filters hard qualification gaps. | `COMPLETED`, `FAILED`, `CANCELLED` |
| `DRAFTING` | Processing | Synthesizes tailored bullet points using verified profile facts and negative correction prompts. | `VALIDATING`, `FAILED`, `CANCELLED` |
| `VALIDATING` | Guardrail | Evaluates NLI claim entailment ($P_{\text{entail}} \ge 0.85$), inspects ATS reading order, detects hallucinated metrics. | `DRAFTING` (retry), `AWAITING_APPROVAL`, `FAILED` |
| `AWAITING_APPROVAL`| **HITL Gate 2** | Displays final document preview alongside evidence citations. Requires explicit user signature before export. | `COMPILING`, `ROLLED_BACK`, `CANCELLED` |
| `COMPILING` | Processing | Compiles Typst source into vector PDF in under 50 ms. Formats fallback editable DOCX. Computes SHA-256. | `COMPLETED`, `FAILED`, `CANCELLED` |
| `COMPLETED` | Terminal Success | Final artifact sealed in Artifact Vault. Emits `WORKFLOW_COMPLETED`. | `IDLE` (via `RESET`) |
| `FAILED` | Terminal Error | Logs error code and diagnostic stack trace (no PII). Emits `WORKFLOW_FAILED`. | `ROLLED_BACK` |
| `ROLLED_BACK` | Compensation | Reverts partial database inserts to restore previous stable checkpoint. | `IDLE` (via `RESET`) |
| `CANCELLED` | Terminal User Abort| User explicitly stopped execution via CLI or GUI cancel button. | `IDLE` (via `RESET`) |

---

## 4. Human-in-the-Loop (HITL) Checkpoint Protocols

### Checkpoint 1: Profile Fact Confirmation (`AWAITING_REVIEW`)
- **Trigger:** Extraction confidence score $< 0.85$, conflicting graduation/employment dates, or unverified claims.
- **Guarantee:** No unverified fact can transition to `USER_CONFIRMED` without explicit human input.
- **User Actions:**
  - `CONFIRM`: Marks `verification_status = USER_CONFIRMED`.
  - `EDIT`: Corrects fact text, then marks `USER_CONFIRMED`.
  - `REJECT`: Marks `verification_status = REJECTED` (quarantined from all future documents).
- **Audit Record:** Emits `HITL_REVIEW_COMPLETED` with timestamp and user action ID.

### Checkpoint 2: Final Artifact Approval (`AWAITING_APPROVAL`)
- **Trigger:** Document passed post-flight NLI and ATS validation, or retry loop exhausted.
- **Guarantee:** No PDF or DOCX file can be written to final disk storage or marked `APPROVED` without human review.
- **User Actions:**
  - `APPROVE`: Transitions to `COMPILING`.
  - `REJECT`: Transitions to `ROLLED_BACK`.
- **Audit Record:** Emits `HITL_APPROVAL_COMPLETED` with timestamp and user signature hash.

---

## 5. Automated Re-drafting & Self-Healing Loop

```text
[ VALIDATING ]
      │
      ├── Claim fails NLI entailment (P_entail < 0.85) OR Hallucinated Metric Detected
      │
      ▼
Check Retry Counter:
  ├── Retries < 2 ────► Increment Counter ────► Inject Negative Constraint ────► [ DRAFTING ]
  │
  └── Retries >= 2 ───► Flag Bullets for Review ─────────────────────────────► [ AWAITING_APPROVAL ]
```

- **Negative Constraint Injection Example:**
  *"Do NOT include the unverified metric 'reduced latency by 40%'. Ground your bullet strictly in the excerpt: 'Implemented caching layer using Redis'."*
- **Bounded Safety:** If the model fails 2 consecutive times, the system refuses to guess, terminating the loop and escalating directly to the human reviewer.

# CareerForge AI — Security Checklist & Phase Gate Audits
## Phase-by-Phase Security Verification Criteria

**Document Purpose:** Mandatory operational checklist applied at every phase release gate. No phase can be closed until every checklist item in that phase passes verification.  
**Auditor:** Engineering Lead / Security Reviewer  
**Status:** Active Security Standard  

---

## Phase 0 — Design & Architecture Security Gate
- [x] **TH-SPOOF-01 Architecture:** Session token authentication specified for all Tauri-to-FastAPI endpoints.
- [x] **Air-Gapped Constraint:** Zero third-party cloud API dependencies declared in requirements or scope.
- [x] **Immutable Provenance:** Relational schema enforces foreign key references from generated artifacts to `evidence_nodes`.
- [x] **PII Redaction Policy:** Formal rule prohibiting raw PII in `agent_telemetry_logs` and `WorkflowEvent.metadata`.
- [x] **STRIDE Threat Model:** Complete STRIDE audit documented in `docs/threat_model.md`.

---

## Phase 1 — Infrastructure & Monolith Core Security Gate
- [ ] **Localhost Binding:** FastAPI explicitly configured to bind to `127.0.0.1` only (`host="127.0.0.1"`). Binds to `0.0.0.0` fail gate.
- [ ] **IPC Authentication:** Requests without `X-Session-Token` header receive `401 Unauthorized`.
- [ ] **Subprocess Containment:** Closing Tauri desktop window cleanly terminates FastAPI background process within 3 seconds.
- [ ] **PII Scrubbing in Logs:** Unit test verifies that logging strings with dummy phone/email patterns outputs `[REDACTED]`.
- [ ] **Network Egress Test:** Wireshark / Windows netstat test confirms 0 outbound socket connections during 60s idle monitoring.

---

## Phase 2 — Ingestion Armor & Evidence Extraction Security Gate
- [ ] **Magic Byte Verification:** File whose header bytes do not match extension (e.g. ZIP named `.pdf`) is rejected with `REJECTED: magic_byte_mismatch`.
- [ ] **Active Content Stripping:** PDF with embedded `/JavaScript` or `/JS` stream rejected with `REJECTED: active_content_detected`.
- [ ] **Macro Rejection:** Macro-enabled Word documents (`.docm`) are rejected with `REJECTED: unsupported_format`.
- [ ] **Decompression Bomb Guard:** Files exceeding 50 MB uncompressed or 10:1 ratio are rejected with `REJECTED: decompression_bomb`.
- [ ] **Path Traversal Defense:** Inputs containing `../` or relative paths resolve to `PathTraversalError`.
- [ ] **Indirect Prompt Injection Scrubber:** Test inputs with `"Ignore previous instructions"` flag `INJECTION_SUSPECTED` and never reach LLM.
- [ ] **Presidio Offline PII Masking:** Test candidate resume has email/phone redacted in LLM prompt context while original raw file remains intact.
- [ ] **HITL Review Queue Quarantine:** Claims with confidence $< 0.85$ are quarantined in `NEEDS_REVIEW`; 0 auto-confirmations without user action.

---

## Phase 3 — Job Intelligence & Hybrid Retrieval Security Gate
- [ ] **Untrusted Job Description Armor:** Scraped/pasted JDs pass through `InjectionScrubber` before extraction.
- [ ] **Canary Token Verification:** Cryptographic canary token injected in system prompt; output checked for unauthorized canary echo.
- [ ] **No Hallucinated Direct Matches:** Unit test confirms mandatory requirement with 0 profile evidence is classified as `GAP`, never `DIRECT_MATCH`.
- [ ] **Semantic Guardrail:** Similarity score $> 0.90$ on unconfirmed evidence is classified as `PARTIAL_MATCH`, never `DIRECT_MATCH`.

---

## Phase 4 — Document Generation & Approval Gate Security Gate
- [ ] **Evidence Citation Invariant:** Pydantic model validation rejects any `BulletPoint` without a valid `primary_evidence_id`.
- [ ] **Metric Claim Grounding:** Pydantic model validation rejects `contains_metric=True` when `metric_evidence_id` is null.
- [ ] **HITL Approval Enforcement:** Export endpoint returns `403 Forbidden` if `approval_status != APPROVED`.
- [ ] **Banned Filler Phrases:** Post-generation filter flags and removes generic fluff (`"motivated self-starter"`).
- [ ] **Original Profile Immutability:** Generated resume drafts never overwrite or mutate the underlying `career_profiles` table.

---

## Phase 5 — Post-Flight Guardrails & ATS Validation Security Gate
- [ ] **NLI Entailment Classifier:** Cross-encoder verifies all bullet claims; bullets with $P_{\text{entail}} < 0.85$ are quarantined.
- [ ] **Retry Ceiling:** Validation failure triggers maximum 2 re-draft retries before deterministically escalating to human user.
- [ ] **ATS Text Extractability:** Headless `pdfminer.six` extraction recovers 100% of characters from generated Typst PDF.
- [ ] **Heading Order Verification:** PDF sections verified in correct logical hierarchy without tabular traps.

---

## Phase 6 — UI & Integrated Terminal Security Gate
- [ ] **Shell Execution Sandbox:** Embedded terminal input is AST-parsed; commands with `;`, `|`, `&&`, `>`, `$()` are rejected with `CommandValidationError`.
- [ ] **Tauri CSP Lockdown:** Content Security Policy strictly permits `'self'` and `127.0.0.1`.
- [ ] **Visual Event Integrity:** UI displays workflow state sourced exclusively from WebSocket events, never inferring state from animations.
- [ ] **Reduced-Motion Compliance:** Respects OS `prefers-reduced-motion` setting by disabling particle animations and camera moves.

---

## Phase 7 — Application Tracker & Vault Security Gate
- [ ] **Artifact Vault Tamper Check:** Altering 1 byte in a generated PDF file causes `ArtifactVault.verify()` to fail with `CHECKSUM_MISMATCH`.
- [ ] **Profile Revision Freezing:** Updating profile to Revision $N+1$ does not alter sealed application records referencing Revision $N$.
- [ ] **Append-Only History:** Application status transitions can only be appended; historical log updates raise database integrity errors.

---

## Phase 8 — Production Packaging & Release Security Gate
- [ ] **100% Groundedness Benchmark:** Golden dataset eval test suite passes with 0 hallucinated claims ($P_{\text{entail}} \ge 0.85$).
- [ ] **Air-Gapped Isolation Test:** Full end-to-end workflow executed with network adapter physically disabled; 0 network errors recorded.
- [ ] **Zero Secrets in Binaries:** PyInstaller bundle and Git repo scanned with `detect-secrets`; 0 API keys or private tokens detected.
- [ ] **User-Controlled Data Deletion:** `careerforge profile wipe` completely purges all local databases, artifacts, and logs.

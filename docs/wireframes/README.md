# CareerForge AI — Interface Wireframe Specifications
## Visual Layouts, Component Hierarchies & Interaction Contracts

**Document Purpose:** ASCII and structural wireframes for all primary application screens. Defines UI component hierarchy, Human-in-the-Loop review gates, and dual-interface layouts.  
**Parent Document:** `CareerForge_AI_Project_Blueprint.md` (Sections 2–4)  
**Status:** Approved for Implementation (Acceptance Gate 0.5)  

---

## 1. Global Application Shell

```text
+---------------------------------------------------------------------------------------------------------+
| [C] CAREERFORGE AI  |  Profile: Alex Chen (Rev 1)  |  Model: Mistral-3-8B [ONLINE]  |  [Status: IDLE]   |
+---------------------------------------------------------------------------------------------------------+
| [NAV]             | [MAIN VIEWPORT]                                                                     |
| Overview          |                                                                                     |
| Profile Studio    |                                                                                     |
| Documents         |   (Active Page View rendered here)                                                  |
| Job Intelligence  |                                                                                     |
| Resume Studio     |                                                                                     |
| Cover Letter      |                                                                                     |
| Tracker           |                                                                                     |
| Agent Workspace   |                                                                                     |
| Settings          |                                                                                     |
+-------------------+-------------------------------------------------------------------------------------+
| [TERMINAL PANEL: xterm.js]  [Max] [Clear] [X]                                                           |
| careerforge > _                                                                                         |
+---------------------------------------------------------------------------------------------------------+
```

---

## 2. Screen 1: Overview Dashboard

```text
+---------------------------------------------------------------------------------------------------------+
| DASHBOARD OVERVIEW                                                                                      |
+-----------------------------------+----------------------------------+----------------------------------+
| PROFILE COMPLETENESS              | ACTIVE WORKFLOW STATUS           | TARGET APPLICATIONS              |
| [===================     ] 78%    | State: IDLE                      | [Applied: 3]  [Interviewing: 1]  |
| - Verified Skills: 14             | Last Run: Resume Gen (RUN-001)   | [Drafts: 2]   [Offers: 0]        |
| - Pending Review: 3 [Review Now]  | Runtime: 1m 24s                  | Recent: Starlight AI (Applied)   |
+-----------------------------------+----------------------------------+----------------------------------+
| RECENT JOB MATCHES                               | GENERATED ARTIFACTS (VAULT)                          |
| 1. Starlight AI — ML Systems (100% Match)        | 1. Alex_Chen_StarlightAI_Resume.pdf [Approved]      |
| 2. CloudCorp — Backend Intern (85% Match)        | 2. CloudCorp_Cover_Letter.docx [Approved]           |
| 3. DeepScale — Data Engineer (Gap: Kubernetes)   | 3. Alex_Chen_Technical_Resume_v1.pdf [Approved]      |
+--------------------------------------------------+------------------------------------------------------+
| SYSTEM HEALTH MONITOR:  FastAPI: 127.0.0.1:8000 [OK] | Ollama: 11434 [OK] | GPU VRAM: 4.8 / 8.0 GB [OK] |
+---------------------------------------------------------------------------------------------------------+
```

---

## 3. Screen 2: Career Profile Review Queue (HITL Checkpoint 1)

```text
+---------------------------------------------------------------------------------------------------------+
| CAREER PROFILE  >  REVIEW QUEUE (HITL CHECKPOINT 1)                                                     |
| Confirm or reject facts extracted with confidence < 0.85 or with conflicting dates.                     |
+---------------------------------------------------------------------------------------------------------+
| PENDING REVIEW ITEMS (3 ITEMS AWAITING HUMAN CONFIRMATION)                                              |
|                                                                                                         |
|  [CARD 1] CLAIM: "Spearheaded Kafka event pipeline migration"                                           |
|  Source: alex_chen_project_report.pdf (Page 3)  |  Type: Responsibility  |  Confidence: 0.78           |
|  Raw Excerpt: "Assisted senior engineers in evaluating Kafka consumer group rebalancing..."             |
|  Issue: Extracted text implies sole leadership ("Spearheaded") while raw text indicates "Assisted".    |
|                                                                                                         |
|  [ EDIT CLAIM TEXT ] ────────────────────────────────────────────────────────┐                         |
|  | Assisted in evaluating Kafka consumer group rebalancing                   |                         |
|  └───────────────────────────────────────────────────────────────────────────┘                         |
|  [ CONFIRM AS EDITED ]           [ REJECT CLAIM ]                                                       |
| ------------------------------------------------------------------------------------------------------- |
|  [CARD 2] CLAIM: "Graduation Year: 2025"                                                                |
|  Source: transcript_2024.pdf (Page 1) vs resume.pdf (Page 1)  |  Type: Date  |  Confidence: Conflict     |
|  Conflict: resume.pdf states graduation as 2026; transcript states anticipated 2025.                   |
|  [ SELECT: 2026 (Confirmed) ]    [ SELECT: 2025 ]                                                       |
+---------------------------------------------------------------------------------------------------------+
```

---

## 4. Screen 3: Job Match Report & Gap Analysis

```text
+---------------------------------------------------------------------------------------------------------+
| JOB INTELLIGENCE  >  MATCH REPORT: Starlight AI (Junior Backend Systems Engineer)                       |
| Profile: Alex Chen (Rev 1)  |  Mandatory Coverage: 100%  |  Keywords: 85.7%                             |
+---------------------------------------------------------------------------------------------------------+
| [✓] DIRECT MATCHES (ALL BACKED BY VERIFIED EVIDENCE)                                                    |
|  • FastAPI (Mandatory)  ────────► Backed by: EVI-2026-0002 (CloudCorp Internship, 2 yrs)               |
|  • Python (Mandatory)   ────────► Backed by: EVI-2026-0001 (Coursework & 3 verified projects)           |
|  • PostgreSQL (Mand)    ────────► Backed by: EVI-2026-0001 (Production REST service)                   |
|                                                                                                         |
| [~] PARTIAL MATCHES                                                                                     |
|  • Redis Caching (Preferred) ───► EVI-2026-0003: Used for latency optimization, but no cluster setup.   |
|    Tailoring Recommendation: Highlight Redis latency reduction (35%) in Experience section.             |
|                                                                                                         |
| [!] GENUINE GAPS (MANDATORY & PREFERRED MISSING FROM PROFILE)                                           |
|  • Kubernetes (Preferred) ──────► No verified evidence found in profile.                                |
|    Explanation: Candidate has Docker experience, but no container orchestration records.               |
|                                                                                                         |
| [ GENERATE TAILORED RESUME ]         [ EXPORT MATCH REPORT (JSON) ]                                     |
+---------------------------------------------------------------------------------------------------------+
```

---

## 5. Screen 4: Resume Studio & Approval Gate (HITL Checkpoint 2)

```text
+---------------------------------------------------------------------------------------------------------+
| RESUME STUDIO  >  DRAFT PREVIEW & APPROVAL GATE (HITL CHECKPOINT 2)                                     |
| Job: Starlight AI  |  Template: Student Technical (Typst)  |  Approval Status: [PENDING REVIEW]         |
+----------------------------------------------------+----------------------------------------------------+
| DOCUMENT PREVIEW (TYPST COMPILED)                  | EVIDENCE GROUNDING & VALIDATION REPORT             |
|                                                    |                                                    |
| ALEX CHEN                                          | [✓] NLI Groundedness: 100% (Min Score: 0.92)       |
| alex.chen@example.com | Seattle, WA                | [✓] ATS Compliance: 100% (Text extractable)        |
|                                                    | [✓] Keyword Coverage: 85.7% (6/7 keywords)         |
| EDUCATION                                          |                                                    |
| B.Tech in Computer Science — MIT Manipal           | CLAIM CITATIONS:                                   |
| CGPA: 8.9 / 10.0 | Expected 2026                   | • Bullet 1: [EVI-0001] "Architected event..."     |
|                                                    | • Metric 10k users: [EVI-0001] Verified            |
| TECHNICAL PROJECTS                                 | • Bullet 2: [EVI-0003] "Reduced p99 by 35%..."    |
| EventStream Engine (FastAPI, Redis)                |                                                    |
| • Architected an event ingestion pipeline using    | GUARDRAIL AUDIT:                                   |
|   FastAPI and Redis, serving 10k users.            | - Hallucinated metrics: 0                          |
| • Reduced API response latency by 35%.             | - Banned filler phrases: 0                         |
|                                                    | - Unbacked claims: 0                               |
|                                                    |                                                    |
| [ SCROLL TO BOTTOM TO ENABLE APPROVAL ]            |                                                    |
|                                                    | [ APPROVE & SEAL IN VAULT ]    [ REJECT DRAFT ]    |
+----------------------------------------------------+----------------------------------------------------+
```

---

## 6. Screen 5: 2D DAG Workflow Workspace (React Flow)

```text
+---------------------------------------------------------------------------------------------------------+
| AGENT WORKSPACE  >  WORKFLOW EXECUTION GRAPH (RUN-2026-0001)                                            |
| View Mode: [2D DAG (Active)]  [3D Voxel Factory (Toggle)]  |  Status: [AWAITING_APPROVAL]               |
+---------------------------------------------------------------------------------------------------------+
|                                                                                                         |
|  [INGESTION]  ──►  [EXTRACTION]  ──►  [CURATION]  ──►  [JOB ANALYST]  ──►  [MATCHING]                  |
|    (Green)            (Green)           (Green)           (Green)           (Green)                     |
|     120ms              850ms             340ms             1.2s              450ms                      |
|                                                                                │                        |
|                                                                                ▼                        |
|                                             [COMPILING]  ◄──  [APPROVAL]  ◄── [VALIDATION]  ◄── [DRAFT] |
|                                               (Idle)          (Orange!)        (Green)           (Green)|
|                                                0ms             WAITING          320ms             2.1s  |
|                                                                                   │ (Retry: 0)          |
|                                                                                   └── (Loop back if P<0.85)
+---------------------------------------------------------------------------------------------------------+
| SELECTED NODE: [APPROVAL GATE]                                                                          |
| - Stage: Awaiting User Signature                                                                        |
| - Input: Validated Resume Payload (RSM-2026-0001)                                                        |
| - Output: Awaiting User Action in Resume Studio                                                         |
| - Latency: Paused on Human Gate (2m 14s elapsed)                                                        |
+---------------------------------------------------------------------------------------------------------+
```

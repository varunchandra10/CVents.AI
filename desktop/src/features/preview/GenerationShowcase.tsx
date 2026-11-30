import { FC, useEffect, useState } from "react";
import { ResumePreview, ResumeData } from "./ResumePreview";
import { CoverLetterPreview, CoverLetterData } from "./CoverLetterPreview";
import { EvidenceInspector, EvidenceDetail } from "./EvidenceInspector";
import { getSessionToken, API_BASE_URL } from "../../api/client";
import {
  FileText,
  Mail,
  ShieldCheck,
  CheckCircle2,
  Sparkles,
} from "lucide-react";

const FALLBACK_EVIDENCE: Record<string, EvidenceDetail> = {
  "EVD-2026-0001": {
    evidence_id: "EVD-2026-0001",
    project_file: "projects/raft_distributed_consensus.md",
    line_range: "L42-L58",
    claim_type: "ARCHITECTURE",
    requirement_id: "REQ-2026-0001",
    requirement_text: "Experience with Go and distributed consensus algorithms (Raft).",
    source_excerpt:
      "Architected a Raft consensus engine in Go implementing leader election, log compaction, and randomized election timeouts. Handled simulated network partitions across 5 nodes with zero split-brain incidents.",
    entailment_score: 0.96,
    anti_ai_tropes_detected: 0,
    status: "DIRECT_MATCH",
  },
  "EVD-2026-0002": {
    evidence_id: "EVD-2026-0002",
    project_file: "projects/telemetry_stream_gateway.md",
    line_range: "L18-L34",
    claim_type: "CONCURRENCY_MODEL",
    requirement_id: "REQ-2026-0002",
    requirement_text: "High-throughput Kafka streaming and concurrent queue pipelines.",
    source_excerpt:
      "Engineered concurrent Kafka consumers using worker pools and buffered channels; processed 140,000 telemetry events per second while maintaining p99 processing latency below 12ms.",
    entailment_score: 0.93,
    anti_ai_tropes_detected: 0,
    status: "DIRECT_MATCH",
  },
  "EVD-2026-0003": {
    evidence_id: "EVD-2026-0003",
    project_file: "projects/query_engine_optimization.md",
    line_range: "L65-L81",
    claim_type: "METRIC",
    requirement_id: "REQ-2026-0003",
    requirement_text: "PostgreSQL query optimization, partitioning, and schema tuning.",
    source_excerpt:
      "Optimized analytical queries by introducing BRIN indexation on timestamp series and range partitioning on tenant IDs, reducing p99 analytical query latency from 840ms to 62ms.",
    entailment_score: 0.94,
    anti_ai_tropes_detected: 0,
    status: "DIRECT_MATCH",
  },
};

const FALLBACK_RESUME: ResumeData = {
  candidate_name: "Alex Mercer",
  candidate_email: "alex.mercer@example.com",
  candidate_phone: "+1 (555) 234-5678",
  candidate_location: "San Francisco, CA",
  candidate_github: "github.com/alexmercer",
  candidate_linkedin: "linkedin.com/in/alexmercer",
  professional_summary:
    "Distributed systems engineer with 6+ years building consensus engines, Kafka streaming telemetry pipelines, and high-throughput query backends.",
  sections: [
    {
      title: "Projects & Systems Experience",
      bullets: [
        {
          text: "Architected Raft consensus engine in Go with leader election and log compaction, handling 5-node network partitions with zero split-brain state divergence.",
          primary_evidence_id: "EVD-2026-0001",
          claim_type: "ARCHITECTURE",
        },
        {
          text: "Engineered concurrent Kafka consumers using worker pools and buffered channels, processing 140,000 events/sec at sub-12ms p99 latency.",
          primary_evidence_id: "EVD-2026-0002",
          claim_type: "CONCURRENCY_MODEL",
        },
        {
          text: "Restructured PostgreSQL telemetry schema with BRIN indexes and range partitioning, reducing p99 analytical query latency from 840ms to 62ms.",
          primary_evidence_id: "EVD-2026-0003",
          claim_type: "METRIC",
        },
      ],
    },
    {
      title: "Technical Skills",
      bullets: [
        {
          text: "Languages & Protocols: Go, Python, C++, SQL, gRPC, Protobuf, Raft, HTTP/2.",
          primary_evidence_id: "EVD-2026-0001",
          claim_type: "IMPLEMENTATION",
        },
        {
          text: "Storage & Infrastructure: Kafka, PostgreSQL, Redis, Docker, Kubernetes, Linux eBPF.",
          primary_evidence_id: "EVD-2026-0002",
          claim_type: "IMPLEMENTATION",
        },
      ],
    },
  ],
};

const FALLBACK_COVER_LETTER: CoverLetterData = {
  candidate_name: "Alex Mercer",
  candidate_email: "alex.mercer@example.com",
  company_name: "Datadog",
  role_title: "Principal Distributed Systems Engineer",
  date_str: "November 24, 2026",
  opening_paragraph:
    "I am writing to express my strong interest in the Principal Distributed Systems Engineer position at Datadog. Having followed Datadog's work on petabyte-scale telemetry streaming, I have focused my engineering career on building fault-tolerant distributed backends that handle relentless ingestion volume without compromising consistency.",
  body_paragraph_1:
    "In my recent work on a distributed consensus engine (EVD-2026-0001), I implemented Raft from the ground up in Go, designing strict state-machine replication, log compaction, and randomized election timers. When validating the engine under chaos-induced network partitions across multi-region clusters, the system maintained linearizable reads and survived leader isolation without data corruption. This directly addresses the high availability and zero-data-loss requirements of Datadog's core telemetry ingestion.",
  body_paragraph_2:
    "Additionally, scaling our telemetry pipeline (EVD-2026-0002) required designing concurrent Kafka worker pools that sustained 140,000 events/sec with bounded memory overhead. Combined with tuning PostgreSQL schema partitioning and BRIN index structures to cut query latency by 92% (EVD-2026-0003), my background aligns directly with the architectural tradeoffs Datadog navigates daily.",
  closing_paragraph:
    "I welcome the opportunity to discuss how my systems engineering experience can help scale Datadog's next-generation telemetry platform. Thank you for your time and consideration.",
  evidence_ids_cited: ["EVD-2026-0001", "EVD-2026-0002", "EVD-2026-0003"],
};

interface GenerationShowcaseProps {
  onBack?: () => void;
}

export const GenerationShowcase: FC<GenerationShowcaseProps> = ({ onBack }) => {
  const [activeTab, setActiveTab] = useState<"resume" | "cover_letter">("resume");
  const [activeEvidenceId, setActiveEvidenceId] = useState<string | null>("EVD-2026-0001");
  const [resumeData, setResumeData] = useState<ResumeData>(FALLBACK_RESUME);
  const [coverLetterData, setCoverLetterData] = useState<CoverLetterData>(FALLBACK_COVER_LETTER);
  const [evidenceMap, setEvidenceMap] = useState<Record<string, EvidenceDetail>>(FALLBACK_EVIDENCE);
  const [approvalStatus, setApprovalStatus] = useState<string>("PENDING_REVIEW");
  const [metrics, setMetrics] = useState<{
    nliScore: string;
    bannedTropes: number;
    atsScore: number;
    claimsVerified: number;
  }>({
    nliScore: "0.943",
    bannedTropes: 0,
    atsScore: 98,
    claimsVerified: 3,
  });

  // Fetch live showcase data from backend
  useEffect(() => {
    const loadShowcase = async () => {
      try {
        const token = await getSessionToken();
        const res = await fetch(`${API_BASE_URL}/generation/showcase-data`, {
          headers: token ? { "X-Session-Token": token } : {},
        });
        if (res.ok) {
          const json = await res.json();
          if (json.resume) setResumeData(json.resume);
          if (json.cover_letter) setCoverLetterData(json.cover_letter);
          if (json.evidence_map) {
            setEvidenceMap(json.evidence_map);
            const firstKey = Object.keys(json.evidence_map)[0];
            if (firstKey) setActiveEvidenceId(firstKey);
          }
          if (json.approval_status) setApprovalStatus(json.approval_status);
          if (json.ats_score !== undefined) {
            setMetrics({
              nliScore: json.nli_entailment?.average_confidence ? Number(json.nli_entailment.average_confidence).toFixed(3) : "0.950",
              bannedTropes: json.anti_ai_linter?.banned_tropes_found ?? 0,
              atsScore: Number(json.ats_score) || 95,
              claimsVerified: json.nli_entailment?.claims_verified ?? 3,
            });
          }
        }
      } catch {
        // use fallbacks cleanly
      }
    };
    loadShowcase();
  }, []);

  return (
    <div className="w-full flex flex-col gap-4 p-6 bg-slate-950 text-slate-100 min-h-screen">
      {/* Top Banner & Mode Selector */}
      <div className="flex flex-col md:flex-row md:items-center justify-between pb-4 border-b border-slate-800 gap-4">
        <div className="flex items-center gap-4">
          {onBack && (
            <button
              onClick={onBack}
              className="px-3 py-1.5 rounded bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-mono font-medium text-sky-400 hover:text-sky-300 transition-colors flex items-center gap-1.5 cursor-pointer shadow-sm"
              title="Return to Multi-Agent Factory"
            >
              ← Back to Factory
            </button>
          )}
          <div>
            <div className="flex items-center gap-2.5">
              <span className="w-2.5 h-2.5 rounded-sm bg-emerald-400" />
              <h1 className="text-xl font-bold font-mono tracking-tight text-slate-100">
                LIVE GENERATION SHOWCASE &amp; EVIDENCE INSPECTOR
              </h1>
            </div>
            <p className="text-xs text-slate-400 mt-1 font-mono">
              Ground-Truth Auditing, Anti-AI Linter Guardrails &amp; Human Approval Gate
            </p>
          </div>
        </div>

        {/* Tab switcher: Resume vs Cover Letter */}
        <div className="flex items-center gap-2">
          <button
            onClick={() => setActiveTab("resume")}
            className={`px-3.5 py-1.5 rounded text-xs font-mono font-medium flex items-center gap-2 transition-all ${
              activeTab === "resume"
                ? "bg-sky-600 text-white font-semibold shadow-sm"
                : "bg-slate-900 border border-slate-800 text-slate-400 hover:text-slate-200"
            }`}
          >
            <FileText className="w-3.5 h-3.5" />
            ATS Technical Resume
          </button>
          <button
            onClick={() => setActiveTab("cover_letter")}
            className={`px-3.5 py-1.5 rounded text-xs font-mono font-medium flex items-center gap-2 transition-all ${
              activeTab === "cover_letter"
                ? "bg-sky-600 text-white font-semibold shadow-sm"
                : "bg-slate-900 border border-slate-800 text-slate-400 hover:text-slate-200"
            }`}
          >
            <Mail className="w-3.5 h-3.5" />
            Tailored Cover Letter
          </button>
        </div>
      </div>

      {/* Safety & Compliance Metrics Pill Bar */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="p-3 bg-slate-900/80 rounded-lg border border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            <span className="text-xs font-mono text-slate-300">NLI Fact Entailment</span>
          </div>
          <span className="text-xs font-mono font-bold text-emerald-400 bg-emerald-950/80 px-2 py-0.5 rounded border border-emerald-800">
            P = {metrics.nliScore} ({metrics.claimsVerified} Verified)
          </span>
        </div>

        <div className="p-3 bg-slate-900/80 rounded-lg border border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            <span className="text-xs font-mono text-slate-300">Anti-AI Trope Guard</span>
          </div>
          <span className="text-xs font-mono font-bold text-emerald-400 bg-emerald-950/80 px-2 py-0.5 rounded border border-emerald-800">
            {metrics.bannedTropes} Banned Tropes
          </span>
        </div>

        <div className="p-3 bg-slate-900/80 rounded-lg border border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-sky-400" />
            <span className="text-xs font-mono text-slate-300">ATS Compliance Score</span>
          </div>
          <span className="text-xs font-mono font-bold text-sky-400 bg-sky-950/80 px-2 py-0.5 rounded border border-sky-800">
            {metrics.atsScore} / 100
          </span>
        </div>
      </div>

      {/* Split Screen Layout: Document Preview (Left) + Evidence Inspector (Right) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 flex-1">
        {/* Left: Document View (8 cols) */}
        <div className="lg:col-span-8 flex flex-col min-h-[580px]">
          {activeTab === "resume" ? (
            <ResumePreview
              resume={resumeData}
              activeEvidenceId={activeEvidenceId}
              onSelectEvidence={setActiveEvidenceId}
              approvalStatus={approvalStatus}
              onApprove={() => setApprovalStatus("APPROVED")}
              className="h-full"
            />
          ) : (
            <CoverLetterPreview
              coverLetter={coverLetterData}
              activeEvidenceId={activeEvidenceId}
              onSelectEvidence={setActiveEvidenceId}
              approvalStatus={approvalStatus}
              onApprove={() => setApprovalStatus("APPROVED")}
              className="h-full"
            />
          )}
        </div>

        {/* Right: Evidence Inspector & Ground-Truth Auditor (4 cols) */}
        <div className="lg:col-span-4 flex flex-col min-h-[580px]">
          <EvidenceInspector
            activeEvidenceId={activeEvidenceId}
            evidenceMap={evidenceMap}
            className="h-full"
          />
        </div>
      </div>
    </div>
  );
};

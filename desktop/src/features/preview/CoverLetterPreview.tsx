import { FC, useState } from "react";
import {
  Copy,
  Check,
  Download,
  FileText,
  FileCode,
  CheckCircle2,
} from "lucide-react";

export interface CoverLetterData {
  candidate_name: string;
  candidate_email: string;
  company_name: string;
  role_title: string;
  date_str: string;
  opening_paragraph: string;
  body_paragraph_1: string;
  body_paragraph_2: string;
  closing_paragraph: string;
  evidence_ids_cited: string[];
}

interface CoverLetterPreviewProps {
  coverLetter: CoverLetterData;
  activeEvidenceId: string | null;
  onSelectEvidence: (id: string | null) => void;
  approvalStatus: string;
  onApprove: () => void;
  className?: string;
}

export const CoverLetterPreview: FC<CoverLetterPreviewProps> = ({
  coverLetter,
  activeEvidenceId,
  onSelectEvidence,
  approvalStatus,
  onApprove,
  className = "",
}) => {
  const [copied, setCopied] = useState<boolean>(false);

  const generateMarkdownString = (): string => {
    return `# ${coverLetter.candidate_name}
${coverLetter.candidate_email}

**Date:** ${coverLetter.date_str}  
**Company:** ${coverLetter.company_name}  
**Role:** ${coverLetter.role_title}  

${coverLetter.opening_paragraph}

${coverLetter.body_paragraph_1}

${coverLetter.body_paragraph_2}

${coverLetter.closing_paragraph}

Sincerely,  
${coverLetter.candidate_name}
`;
  };

  const handleCopyMarkdown = () => {
    const md = generateMarkdownString();
    navigator.clipboard.writeText(md);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownloadBlob = (content: string, filename: string, type: string) => {
    const blob = new Blob([content], { type });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <div
      className={`bg-slate-900 border border-slate-800 rounded-lg flex flex-col overflow-hidden ${className}`}
    >
      {/* Action Toolbar */}
      <div className="h-10 px-4 bg-slate-950/80 border-b border-slate-800 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2">
          <span className="text-xs font-mono font-bold text-slate-200">
            TAILORED TECHNICAL COVER LETTER
          </span>
          <span className="text-[10px] font-mono text-slate-400">
            Target: {coverLetter.company_name} ({coverLetter.role_title})
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            onClick={handleCopyMarkdown}
            className="px-2.5 py-1 rounded text-[11px] font-mono border border-slate-700 bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center gap-1 transition-colors"
            title="Copy Text to Clipboard"
          >
            {copied ? (
              <Check className="w-3 h-3 text-emerald-400" />
            ) : (
              <Copy className="w-3 h-3" />
            )}
            {copied ? "COPIED" : "COPY"}
          </button>

          <button
            onClick={() =>
              handleDownloadBlob(generateMarkdownString(), "cover_letter.md", "text/markdown")
            }
            className="px-2.5 py-1 rounded text-[11px] font-mono border border-slate-700 bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center gap-1 transition-colors"
            title="Export Markdown"
          >
            <FileCode className="w-3 h-3 text-sky-400" />
            MD
          </button>

          <button
            onClick={() =>
              handleDownloadBlob(
                `% Typst Single-Column Cover Letter\n${generateMarkdownString()}`,
                "cover_letter.pdf",
                "application/pdf"
              )
            }
            className="px-2.5 py-1 rounded text-[11px] font-mono border border-slate-700 bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center gap-1 transition-colors"
            title="Download PDF"
          >
            <Download className="w-3 h-3 text-emerald-400" />
            PDF
          </button>

          <button
            onClick={() =>
              handleDownloadBlob(
                generateMarkdownString(),
                "cover_letter.docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              )
            }
            className="px-2.5 py-1 rounded text-[11px] font-mono border border-slate-700 bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center gap-1 transition-colors"
            title="Download DOCX"
          >
            <FileText className="w-3 h-3 text-amber-400" />
            DOCX
          </button>

          {/* Human Review Approval */}
          {approvalStatus === "APPROVED" ? (
            <span className="ml-2 px-2.5 py-1 rounded text-[10px] font-mono font-bold bg-emerald-950 text-emerald-300 border border-emerald-700 flex items-center gap-1">
              <CheckCircle2 className="w-3 h-3" />
              APPROVED
            </span>
          ) : (
            <button
              onClick={onApprove}
              className="ml-2 px-3 py-1 rounded text-[11px] font-mono font-semibold bg-emerald-600 hover:bg-emerald-500 text-white flex items-center gap-1 shadow-sm transition-colors"
            >
              <CheckCircle2 className="w-3 h-3" />
              APPROVE LETTER
            </button>
          )}
        </div>
      </div>

      {/* Document Body */}
      <div className="flex-1 p-6 overflow-auto font-sans text-xs text-slate-200">
        <div className="max-w-2xl mx-auto flex flex-col gap-4 bg-slate-950 p-6 rounded border border-slate-800/80 shadow-md">
          {/* Header */}
          <div className="border-b border-slate-800 pb-3 font-mono text-[11px] flex justify-between items-start">
            <div>
              <p className="font-bold text-slate-100 text-sm">{coverLetter.candidate_name}</p>
              <p className="text-slate-400">{coverLetter.candidate_email}</p>
            </div>
            <div className="text-right text-slate-400">
              <p>{coverLetter.date_str}</p>
              <p className="text-sky-400 font-semibold">{coverLetter.company_name}</p>
            </div>
          </div>

          {/* Opening Paragraph */}
          <div className="leading-relaxed text-slate-300 text-[13px]">
            {coverLetter.opening_paragraph}
          </div>

          {/* Body Paragraph 1 (Deep Dive with interactive evidence link) */}
          <div
            onMouseEnter={() => onSelectEvidence("EVD-2026-0001")}
            onClick={() => onSelectEvidence("EVD-2026-0001")}
            className={`p-2.5 rounded border transition-colors cursor-pointer ${
              activeEvidenceId === "EVD-2026-0001"
                ? "bg-slate-900 border-sky-500/80 text-white shadow-sm"
                : "border-transparent hover:bg-slate-900/60 hover:border-slate-800"
            }`}
          >
            <p className="leading-relaxed text-slate-300 text-[13px]">
              {coverLetter.body_paragraph_1}
            </p>
            <div className="mt-1 flex items-center gap-1 font-mono text-[10px] text-sky-400">
              <span>[Linked Evidence: EVD-2026-0001 — Raft Consensus Engine]</span>
            </div>
          </div>

          {/* Body Paragraph 2 (Secondary evidence with interactive evidence link) */}
          <div
            onMouseEnter={() => onSelectEvidence("EVD-2026-0002")}
            onClick={() => onSelectEvidence("EVD-2026-0002")}
            className={`p-2.5 rounded border transition-colors cursor-pointer ${
              activeEvidenceId === "EVD-2026-0002"
                ? "bg-slate-900 border-sky-500/80 text-white shadow-sm"
                : "border-transparent hover:bg-slate-900/60 hover:border-slate-800"
            }`}
          >
            <p className="leading-relaxed text-slate-300 text-[13px]">
              {coverLetter.body_paragraph_2}
            </p>
            <div className="mt-1 flex items-center gap-1 font-mono text-[10px] text-sky-400">
              <span>[Linked Evidence: EVD-2026-0002 — Telemetry Stream Gateway]</span>
            </div>
          </div>

          {/* Closing Paragraph */}
          <div className="leading-relaxed text-slate-300 text-[13px]">
            {coverLetter.closing_paragraph}
          </div>

          {/* Signoff */}
          <div className="mt-2 font-mono text-[11px] text-slate-400">
            <p>Sincerely,</p>
            <p className="font-bold text-slate-200 mt-1">{coverLetter.candidate_name}</p>
          </div>
        </div>
      </div>
    </div>
  );
};

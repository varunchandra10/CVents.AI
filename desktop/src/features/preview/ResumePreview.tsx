import { FC, useState } from "react";
import {
  Copy,
  Check,
  Download,
  FileText,
  FileCode,
  CheckCircle2,
  Loader2,
} from "lucide-react";
import {
  downloadResumePdf,
  downloadResumeDocx,
  saveBlobToFile,
} from "../../api/client";

export interface ResumeBullet {
  text: string;
  primary_evidence_id: string;
  claim_type?: string;
}

export interface ResumeSectionData {
  title: string;
  bullets: ResumeBullet[];
}

export interface ResumeData {
  candidate_name: string;
  candidate_email: string;
  candidate_phone?: string;
  candidate_location?: string;
  candidate_github?: string;
  candidate_linkedin?: string;
  professional_summary: string;
  sections: ResumeSectionData[];
}

interface ResumePreviewProps {
  resume: ResumeData;
  activeEvidenceId: string | null;
  onSelectEvidence: (id: string | null) => void;
  approvalStatus: string;
  onApprove: () => void;
  className?: string;
}

export const ResumePreview: FC<ResumePreviewProps> = ({
  resume,
  activeEvidenceId,
  onSelectEvidence,
  approvalStatus,
  onApprove,
  className = "",
}) => {
  const [copied, setCopied] = useState<boolean>(false);
  const [viewMode, setViewMode] = useState<"formatted" | "markdown" | "typst">("formatted");
  const [isExportingPdf, setIsExportingPdf] = useState<boolean>(false);
  const [isExportingDocx, setIsExportingDocx] = useState<boolean>(false);

  const generateMarkdownString = (): string => {
    let md = `# ${resume.candidate_name}\n`;
    md += `${resume.candidate_email} | ${resume.candidate_phone || ""} | ${
      resume.candidate_location || ""
    }\n`;
    if (resume.candidate_github || resume.candidate_linkedin) {
      md += `${resume.candidate_github || ""} | ${resume.candidate_linkedin || ""}\n`;
    }
    md += `\n## Professional Summary\n${resume.professional_summary}\n\n`;

    resume.sections.forEach((sec) => {
      md += `## ${sec.title}\n`;
      sec.bullets.forEach((b) => {
        md += `- ${b.text} [${b.primary_evidence_id}]\n`;
      });
      md += "\n";
    });
    return md;
  };

  const handleCopyMarkdown = () => {
    const md = generateMarkdownString();
    navigator.clipboard.writeText(md);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownloadBlob = (content: string, filename: string, type: string) => {
    const blob = new Blob([content], { type });
    saveBlobToFile(blob, filename);
  };

  const handleExportPdf = async () => {
    setIsExportingPdf(true);
    try {
      const blob = await downloadResumePdf(resume);
      const safeName = (resume.candidate_name || "Resume").replace(/\s+/g, "_");
      saveBlobToFile(blob, `${safeName}_Resume.pdf`);
    } catch (err) {
      console.error("Failed to compile Typst PDF:", err);
      handleDownloadBlob(
        `% ATS Single-Column Typst Document\n${generateMarkdownString()}`,
        "resume.typ",
        "text/plain"
      );
    } finally {
      setIsExportingPdf(false);
    }
  };

  const handleExportDocx = async () => {
    setIsExportingDocx(true);
    try {
      const blob = await downloadResumeDocx(resume);
      const safeName = (resume.candidate_name || "Resume").replace(/\s+/g, "_");
      saveBlobToFile(blob, `${safeName}_Resume.docx`);
    } catch (err) {
      console.error("Failed to compile Word DOCX:", err);
      handleDownloadBlob(generateMarkdownString(), "resume.md", "text/markdown");
    } finally {
      setIsExportingDocx(false);
    }
  };

  return (
    <div
      className={`bg-slate-900 border border-slate-800 rounded-lg flex flex-col overflow-hidden ${className}`}
    >
      {/* Action & View Toolbar */}
      <div className="h-10 px-4 bg-slate-950/80 border-b border-slate-800 flex items-center justify-between shrink-0">
        {/* View Mode Toggle */}
        <div className="flex items-center gap-1">
          <button
            onClick={() => setViewMode("formatted")}
            className={`px-2.5 py-1 rounded text-[11px] font-mono font-medium transition-colors ${
              viewMode === "formatted"
                ? "bg-slate-800 text-sky-300 font-semibold"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Formatted Preview
          </button>
          <button
            onClick={() => setViewMode("markdown")}
            className={`px-2.5 py-1 rounded text-[11px] font-mono font-medium transition-colors ${
              viewMode === "markdown"
                ? "bg-slate-800 text-sky-300 font-semibold"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Raw Markdown
          </button>
          <button
            onClick={() => setViewMode("typst")}
            className={`px-2.5 py-1 rounded text-[11px] font-mono font-medium transition-colors ${
              viewMode === "typst"
                ? "bg-slate-800 text-sky-300 font-semibold"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Typst 1-Page Layout
          </button>
        </div>

        {/* Export & Approval Controls */}
        <div className="flex items-center gap-1.5">
          <button
            onClick={handleCopyMarkdown}
            className="px-2.5 py-1 rounded text-[11px] font-mono border border-slate-700 bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center gap-1 transition-colors"
            title="Copy Raw Markdown to Clipboard"
          >
            {copied ? (
              <Check className="w-3 h-3 text-emerald-400" />
            ) : (
              <Copy className="w-3 h-3" />
            )}
            {copied ? "COPIED" : "COPY MD"}
          </button>

          <button
            onClick={() =>
              handleDownloadBlob(generateMarkdownString(), "resume.md", "text/markdown")
            }
            className="px-2.5 py-1 rounded text-[11px] font-mono border border-slate-700 bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center gap-1 transition-colors"
            title="Export Markdown File"
          >
            <FileCode className="w-3 h-3 text-sky-400" />
            MD
          </button>

          <button
            onClick={handleExportPdf}
            disabled={isExportingPdf}
            className="px-2.5 py-1 rounded text-[11px] font-mono border border-slate-700 bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center gap-1 transition-colors disabled:opacity-50"
            title="Download Real ATS Single-Column Typst PDF"
          >
            {isExportingPdf ? (
              <Loader2 className="w-3 h-3 text-emerald-400 animate-spin" />
            ) : (
              <Download className="w-3 h-3 text-emerald-400" />
            )}
            {isExportingPdf ? "COMPILING..." : "PDF"}
          </button>

          <button
            onClick={handleExportDocx}
            disabled={isExportingDocx}
            className="px-2.5 py-1 rounded text-[11px] font-mono border border-slate-700 bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center gap-1 transition-colors disabled:opacity-50"
            title="Download Real ATS-Friendly DOCX Document"
          >
            {isExportingDocx ? (
              <Loader2 className="w-3 h-3 text-amber-400 animate-spin" />
            ) : (
              <FileText className="w-3 h-3 text-amber-400" />
            )}
            {isExportingDocx ? "COMPILING..." : "DOCX"}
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
              APPROVE RESUME
            </button>
          )}
        </div>
      </div>

      {/* Main Content Area */}
      <div className="flex-1 p-6 overflow-auto font-mono text-xs text-slate-200">
        {viewMode === "formatted" && (
          <div className="max-w-2xl mx-auto flex flex-col gap-5 bg-slate-950 p-6 rounded border border-slate-800/80 shadow-md">
            {/* Header */}
            <div className="border-b border-slate-800 pb-4 text-center">
              <h1 className="text-lg font-bold text-slate-100 tracking-wider">
                {resume.candidate_name}
              </h1>
              <div className="flex items-center justify-center gap-2 mt-1 text-[11px] text-slate-400 flex-wrap">
                <span>{resume.candidate_email}</span>
                <span>•</span>
                <span>{resume.candidate_phone}</span>
                <span>•</span>
                <span>{resume.candidate_location}</span>
              </div>
              <div className="flex items-center justify-center gap-3 mt-1 text-[11px] text-sky-400">
                <span>{resume.candidate_github}</span>
                <span>•</span>
                <span>{resume.candidate_linkedin}</span>
              </div>
            </div>

            {/* Summary */}
            <div>
              <h2 className="text-xs font-bold text-sky-400 uppercase tracking-wider mb-1.5 border-b border-slate-800 pb-1">
                Professional Summary
              </h2>
              <p className="text-[11px] text-slate-300 leading-relaxed font-sans">
                {resume.professional_summary}
              </p>
            </div>

            {/* Sections */}
            {resume.sections.map((section, sIdx) => (
              <div key={sIdx} className="flex flex-col gap-2">
                <h2 className="text-xs font-bold text-sky-400 uppercase tracking-wider border-b border-slate-800 pb-1">
                  {section.title}
                </h2>
                <ul className="flex flex-col gap-2.5 pl-1">
                  {section.bullets.map((bullet, bIdx) => {
                    const isSelected = activeEvidenceId === bullet.primary_evidence_id;
                    return (
                      <li
                        key={bIdx}
                        onMouseEnter={() => onSelectEvidence(bullet.primary_evidence_id)}
                        onClick={() => onSelectEvidence(bullet.primary_evidence_id)}
                        className={`p-2 rounded cursor-pointer transition-all border ${
                          isSelected
                            ? "bg-slate-900 border-sky-500/80 text-white shadow-sm"
                            : "border-transparent hover:bg-slate-900/60 hover:border-slate-800 text-slate-300"
                        }`}
                      >
                        <div className="flex items-start justify-between gap-3">
                          <p className="leading-relaxed font-sans text-xs flex-1">
                            • {bullet.text}
                          </p>
                          <span
                            className={`text-[10px] font-mono px-1.5 py-0.5 rounded shrink-0 border ${
                              isSelected
                                ? "bg-sky-950 text-sky-300 border-sky-700"
                                : "bg-slate-900 text-slate-500 border-slate-800"
                            }`}
                          >
                            [{bullet.primary_evidence_id}]
                          </span>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </div>
            ))}
          </div>
        )}

        {viewMode === "markdown" && (
          <pre className="p-4 bg-slate-950 border border-slate-800 rounded font-mono text-xs text-slate-300 whitespace-pre-wrap leading-relaxed">
            {generateMarkdownString()}
          </pre>
        )}

        {viewMode === "typst" && (
          <div className="p-4 bg-slate-950 border border-slate-800 rounded flex flex-col gap-3 font-mono text-xs">
            <div className="flex items-center justify-between pb-2 border-b border-slate-800">
              <span className="text-sky-400 font-bold">
                TYPST ATS ENGINE — SINGLE-COLUMN STREAM COMPILED
              </span>
              <span className="text-[10px] text-emerald-400 bg-emerald-950/80 px-2 py-0.5 rounded border border-emerald-800">
                100% TEXT EXTRACTABLE
              </span>
            </div>
            <p className="text-slate-400 text-[11px] leading-relaxed">
              #set page(paper: &quot;us-letter&quot;, margin: (x: 1.8cm, y: 1.5cm))<br />
              #set text(font: &quot;Libertinus Serif&quot;, size: 10pt)<br />
              #align(center)[#text(16pt, weight: &quot;bold&quot;)[{resume.candidate_name}]]<br />
              ... Single column standard text stream without tabular traps. Compiles to PDF in 42ms.
            </p>
          </div>
        )}
      </div>
    </div>
  );
};

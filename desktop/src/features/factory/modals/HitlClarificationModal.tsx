import { FC, useEffect, useState } from "react";
import {
  factoryAtsFeedback,
  factoryClarify,
  FactorySessionResponse,
} from "../../../api/client";

interface HitlClarificationModalProps {
  session: FactorySessionResponse | null;
  onSessionUpdated: (updated: FactorySessionResponse) => void;
  onClose: () => void;
}

export const HitlClarificationModal: FC<HitlClarificationModalProps> = ({
  session,
  onSessionUpdated,
  onClose,
}) => {
  const [jdAnswers, setJdAnswers] = useState<Record<string, string>>({});
  const [approvedSkills, setApprovedSkills] = useState<Record<string, boolean>>({});
  const [skillNotes, setSkillNotes] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const isOpen =
    Boolean(session) &&
    (session?.state === "AWAITING_JD_CLARIFICATION" ||
      session?.state === "AWAITING_ATS_FEEDBACK");

  useEffect(() => {
    if (!session) return;
    setErrorMsg(null);
    setSubmitting(false);

    if (session.state === "AWAITING_JD_CLARIFICATION") {
      const defaults: Record<string, string> = {};
      for (const q of session.clarification_questions || []) {
        defaults[q.field] = q.suggested_default || "";
      }
      setJdAnswers(defaults);
    } else if (session.state === "AWAITING_ATS_FEEDBACK") {
      const checks: Record<string, boolean> = {};
      const notes: Record<string, string> = {};
      for (const q of session.clarification_questions || []) {
        checks[q.field] = false;
        notes[q.field] = "";
      }
      setApprovedSkills(checks);
      setSkillNotes(notes);
    }
  }, [session?.session_id, session?.state, session?.loop_count]);

  if (!isOpen || !session) return null;

  const isAgent1 = session.state === "AWAITING_JD_CLARIFICATION";
  const questions = session.clarification_questions || [];

  const handleJdSubmit = async () => {
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const updated = await factoryClarify(session.session_id, jdAnswers);
      onSessionUpdated(updated);
    } catch (err: any) {
      const detailMsg =
        err?.response?.data?.detail?.message ||
        err?.message ||
        "Failed to submit JD clarifications.";
      setErrorMsg(detailMsg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleAtsSubmit = async (passAsIs: boolean) => {
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const selected = Object.entries(approvedSkills)
        .filter(([, checked]) => checked)
        .map(([skill]) => skill);
      const filteredNotes: Record<string, string> = {};
      for (const skill of selected) {
        const note = (skillNotes[skill] || "").trim();
        if (note) filteredNotes[skill] = note;
      }
      const updated = await factoryAtsFeedback(session.session_id, {
        approved_skills: passAsIs ? [] : selected,
        notes: passAsIs ? {} : filteredNotes,
        pass_as_is: passAsIs,
      });
      onSessionUpdated(updated);
    } catch (err: any) {
      const detailMsg =
        err?.response?.data?.detail?.message ||
        err?.message ||
        "Failed to submit ATS feedback.";
      setErrorMsg(detailMsg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      id="hitlModal"
      className="absolute top-14 left-1/2 -translate-x-1/2 z-40 w-[94%] max-w-2xl max-h-[82vh] overflow-y-auto bg-slate-900/95 border border-sky-500/40 shadow-2xl shadow-sky-950/70 rounded-2xl p-5 backdrop-blur-md transition-all duration-300 flex flex-col gap-3.5"
    >
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-sky-500/20 border border-sky-400/50 flex items-center justify-center text-sky-300 text-xs font-mono font-bold">
            {isAgent1 ? "A1" : "A4"}
          </div>
          <div>
            <div className="text-xs font-bold text-sky-300 font-mono tracking-wider flex items-center gap-2">
              {isAgent1 ? "AGENT-1: JD INTAKE & CLARIFIER" : "AGENT-4: ATS GAP REVIEWER"}
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
            </div>
            <div className="text-[11px] text-slate-400">
              {isAgent1
                ? "Missing or ambiguous JD details detected before sending to Agents 2–4"
                : `Personalized review based on your .docx resume (Loop ${session.loop_count + 1}/${session.max_loops})`}
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {!isAgent1 && session.ats_score !== null && session.ats_score !== undefined && (
            <span className="text-[10px] font-mono text-amber-300 bg-amber-950/60 border border-amber-500/40 px-2.5 py-1 rounded-full font-bold">
              ATS MATCH: {session.ats_score.toFixed(1)}% &lt; 90%
            </span>
          )}
          <button
            type="button"
            onClick={onClose}
            className="text-xs text-slate-400 hover:text-white px-2 py-1 rounded border border-slate-700/60 cursor-pointer"
            title="Dismiss"
          >
            ✕
          </button>
        </div>
      </div>

      {/* Error Banner */}
      {errorMsg && (
        <div className="text-xs text-rose-200 bg-rose-950/60 border border-rose-500/40 rounded-lg px-3 py-2">
          {errorMsg}
        </div>
      )}

      {/* Agent-1 Questions */}
      {isAgent1 && (
        <div className="flex flex-col gap-3">
          {questions.map((q) => (
            <div
              key={q.id}
              className="flex flex-col gap-1.5 bg-slate-800/50 border border-slate-700/60 rounded-xl p-3"
            >
              <label className="text-xs font-semibold text-sky-200">{q.prompt}</label>
              <input
                type="text"
                value={jdAnswers[q.field] ?? ""}
                onChange={(e) =>
                  setJdAnswers((prev) => ({ ...prev, [q.field]: e.target.value }))
                }
                placeholder={q.suggested_default || `Enter ${q.field}`}
                className="w-full rounded-lg bg-slate-950/80 border border-slate-700 px-3 py-1.5 text-xs text-slate-100 focus:outline-none focus:border-sky-400"
              />
            </div>
          ))}
        </div>
      )}

      {/* Agent-4 Personalized Gap Questions */}
      {!isAgent1 && (
        <div className="flex flex-col gap-2.5">
          {questions.map((q) => {
            const checked = Boolean(approvedSkills[q.field]);
            return (
              <div
                key={q.id}
                className={`flex flex-col gap-2 p-3 rounded-xl border transition-all ${
                  checked
                    ? "bg-slate-800 border-sky-500/60 ring-1 ring-sky-400/30"
                    : "bg-slate-800/40 border-slate-700/60"
                }`}
              >
                <label className="flex items-start gap-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={(e) =>
                      setApprovedSkills((prev) => ({ ...prev, [q.field]: e.target.checked }))
                    }
                    className="mt-0.5 accent-sky-400 cursor-pointer"
                  />
                  <div className="flex-1 text-xs text-slate-200 leading-relaxed">
                    <span className="font-mono font-bold text-sky-300 mr-1.5">[{q.field}]</span>
                    {q.prompt}
                  </div>
                </label>
                {checked && (
                  <input
                    type="text"
                    value={skillNotes[q.field] ?? ""}
                    onChange={(e) =>
                      setSkillNotes((prev) => ({ ...prev, [q.field]: e.target.value }))
                    }
                    placeholder={`Optional: brief bullet on how you used ${q.field} in a project`}
                    className="w-full rounded-lg bg-slate-950/80 border border-slate-700 px-3 py-1.5 text-[11px] text-slate-100 focus:outline-none focus:border-sky-400"
                  />
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Action Footer */}
      <div className="flex items-center justify-between pt-1 gap-2 flex-wrap">
        <span className="text-[10px] text-slate-500 font-mono">
          Anti-Hallucination Safe • User Confirmed
        </span>
        <div className="flex items-center gap-2">
          {!isAgent1 && (
            <button
              type="button"
              disabled={submitting}
              onClick={() => handleAtsSubmit(true)}
              className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 font-mono font-bold text-xs border border-slate-600/60 transition-all cursor-pointer disabled:opacity-50"
            >
              PASS AS-IS
            </button>
          )}
          <button
            type="button"
            disabled={submitting}
            onClick={() => (isAgent1 ? handleJdSubmit() : handleAtsSubmit(false))}
            className="px-5 py-2 rounded-xl bg-gradient-to-r from-sky-600 via-blue-600 to-indigo-600 hover:from-sky-500 hover:to-blue-500 text-white font-mono font-bold text-xs shadow-lg shadow-sky-900/40 border border-sky-400/40 flex items-center gap-2 transition-all active:scale-95 cursor-pointer disabled:opacity-50"
          >
            <span>
              {submitting
                ? "PROCESSING..."
                : isAgent1
                ? "CONFIRM JD & RUN AGENTS"
                : "APPLY & REBUILD (.DOCX)"}
            </span>
            <span>▶</span>
          </button>
        </div>
      </div>
    </div>
  );
};

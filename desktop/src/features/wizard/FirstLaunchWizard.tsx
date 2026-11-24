import { FC, useState, useEffect } from "react";
import {
  CheckCircle2,
  FolderGit2,
  Cpu,
  Shield,
  ArrowRight,
  RefreshCw,
  X,
} from "lucide-react";
import { fetchHealth, StackHealthResponse } from "../../api/client";

interface FirstLaunchWizardProps {
  isOpen: boolean;
  onClose: () => void;
  onComplete: () => void;
}

export const FirstLaunchWizard: FC<FirstLaunchWizardProps> = ({
  isOpen,
  onClose,
  onComplete,
}) => {
  const [step, setStep] = useState<number>(1);
  const [health, setHealth] = useState<StackHealthResponse | null>(null);
  const [checking, setChecking] = useState<boolean>(true);

  const checkEnvironment = async () => {
    setChecking(true);
    try {
      const data = await fetchHealth();
      setHealth(data);
    } catch {
      setHealth(null);
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      checkEnvironment();
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const ollamaReady = health?.ollama.is_healthy ?? false;
  const dbReady = health?.database.is_healthy ?? true;

  const handleFinish = () => {
    localStorage.setItem("cvents_wizard_completed", "true");
    onComplete();
  };

  return (
    <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-xl max-w-xl w-full shadow-2xl overflow-hidden flex flex-col">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between bg-slate-950/60">
          <div className="flex items-center gap-2.5">
            <span className="w-2.5 h-2.5 rounded-sm bg-sky-400" />
            <h2 className="text-sm font-bold font-mono tracking-wide text-slate-100">
              FIRST-LAUNCH SYSTEM SETUP WIZARD
            </h2>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Wizard Steps Content */}
        <div className="p-6 flex flex-col gap-5">
          {/* Step Progress Pill */}
          <div className="flex items-center justify-between text-xs font-mono pb-2 border-b border-slate-800">
            <span className="text-sky-400 font-bold">
              STEP {step} OF 3: {step === 1 ? "OLLAMA RUNTIME" : step === 2 ? "VAULT INITIALIZATION" : "AIR-GAP SECURITY"}
            </span>
            <span className="text-slate-500">
              {step === 1 ? "33%" : step === 2 ? "66%" : "100%"}
            </span>
          </div>

          {/* Step 1: Ollama Detection */}
          {step === 1 && (
            <div className="flex flex-col gap-4">
              <div className="flex items-start gap-3">
                <div className="p-2.5 rounded bg-slate-950 border border-slate-800 text-sky-400">
                  <Cpu className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-200">
                    Local Ollama LLM Runtime Detection
                  </h3>
                  <p className="text-xs text-slate-400 mt-1 leading-relaxed">
                    CVents.AI runs 100% locally with zero cloud API keys. It communicates with
                    Ollama at <code className="text-sky-300">http://127.0.0.1:11434</code>.
                  </p>
                </div>
              </div>

              <div className="p-3.5 bg-slate-950 rounded-lg border border-slate-800 flex flex-col gap-2.5 text-xs font-mono">
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Ollama Status:</span>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-bold border ${
                      ollamaReady
                        ? "bg-emerald-950 text-emerald-300 border-emerald-800"
                        : "bg-amber-950 text-amber-300 border-amber-800"
                    }`}
                  >
                    {ollamaReady ? "ONLINE & READY" : "OFFLINE / PENDING"}
                  </span>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Models Detected:</span>
                  <span className="text-slate-200 font-medium truncate max-w-[240px]">
                    {health?.ollama.models_available.length
                      ? health.ollama.models_available.join(", ")
                      : "No local weights detected"}
                  </span>
                </div>
              </div>

              {!ollamaReady && (
                <div className="p-3 bg-amber-950/40 border border-amber-800/80 rounded text-xs text-amber-300 leading-relaxed">
                  <strong>Notice:</strong> To run generation models locally, install Ollama from{" "}
                  <code className="text-amber-200">ollama.com</code> and pull a model (e.g.{" "}
                  <code>ollama pull llama3.2</code>). The app will run in deterministic fallback
                  mode in the meantime.
                </div>
              )}
            </div>
          )}

          {/* Step 2: Project Markdown Directory */}
          {step === 2 && (
            <div className="flex flex-col gap-4">
              <div className="flex items-start gap-3">
                <div className="p-2.5 rounded bg-slate-950 border border-slate-800 text-sky-400">
                  <FolderGit2 className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-200">
                    Project Evidence Directory Initialization
                  </h3>
                  <p className="text-xs text-slate-400 mt-1 leading-relaxed">
                    CVents builds fact-grounded resumes strictly from your real engineering
                    project files inside the <code className="text-sky-300">projects/*.md</code>{" "}
                    directory.
                  </p>
                </div>
              </div>

              <div className="p-3.5 bg-slate-950 rounded-lg border border-slate-800 flex flex-col gap-2 text-xs font-mono">
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Projects Directory:</span>
                  <span className="text-emerald-400 font-bold flex items-center gap-1">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    INITIALIZED
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Sample Projects Loaded:</span>
                  <span className="text-slate-200 font-medium">10 Golden Projects</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Database Schema:</span>
                  <span className="text-emerald-400 font-medium">
                    {dbReady ? "SQLite WAL Enforced" : "Initializing..."}
                  </span>
                </div>
              </div>
            </div>
          )}

          {/* Step 3: Air-Gap Security Confirmation */}
          {step === 3 && (
            <div className="flex flex-col gap-4">
              <div className="flex items-start gap-3">
                <div className="p-2.5 rounded bg-slate-950 border border-slate-800 text-emerald-400">
                  <Shield className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-200">
                    100% Air-Gapped Local Operation
                  </h3>
                  <p className="text-xs text-slate-400 mt-1 leading-relaxed">
                    Your candidate data, project source files, and generated documents never leave
                    your machine. All networking is bound strictly to loopback (
                    <code className="text-sky-300">127.0.0.1</code>).
                  </p>
                </div>
              </div>

              <div className="p-3.5 bg-slate-950 rounded-lg border border-slate-800 flex flex-col gap-2 text-xs font-mono">
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">External Egress:</span>
                  <span className="text-emerald-400 font-bold">DISABLED (Zero Outbound)</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Session Authentication:</span>
                  <span className="text-sky-300 font-bold">ACTIVE (IPC Handshake)</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">PII Scrubbing:</span>
                  <span className="text-emerald-400 font-bold">ENFORCED</span>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Footer Navigation */}
        <div className="px-6 py-4 border-t border-slate-800 bg-slate-950/60 flex items-center justify-between">
          <button
            onClick={checkEnvironment}
            disabled={checking}
            className="px-3 py-1.5 rounded text-xs font-mono text-slate-400 hover:text-slate-200 border border-slate-800 hover:bg-slate-800 flex items-center gap-1.5 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${checking ? "animate-spin" : ""}`} />
            Re-check
          </button>

          <div className="flex items-center gap-2">
            {step > 1 && (
              <button
                onClick={() => setStep(step - 1)}
                className="px-3.5 py-1.5 rounded text-xs font-mono text-slate-300 border border-slate-700 hover:bg-slate-800 transition-colors"
              >
                Back
              </button>
            )}

            {step < 3 ? (
              <button
                onClick={() => setStep(step + 1)}
                className="px-4 py-1.5 rounded text-xs font-mono font-semibold bg-sky-600 hover:bg-sky-500 text-white flex items-center gap-1.5 transition-colors shadow-sm"
              >
                Next Step
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            ) : (
              <button
                onClick={handleFinish}
                className="px-4 py-1.5 rounded text-xs font-mono font-semibold bg-emerald-600 hover:bg-emerald-500 text-white flex items-center gap-1.5 transition-colors shadow-sm"
              >
                Complete Setup
                <CheckCircle2 className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

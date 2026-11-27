let audioCtx: AudioContext | null = null;

function getAudioContext(): AudioContext | null {
  if (typeof window === "undefined") return null;
  const AudioContextClass = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
  if (!audioCtx && AudioContextClass) {
    try {
      audioCtx = new AudioContextClass();
    } catch {
      // AudioContext blocked or not supported
    }
  }
  if (audioCtx && audioCtx.state === "suspended") {
    audioCtx.resume().catch(() => {});
  }
  return audioCtx;
}

export function playBeep(freq = 440, type: OscillatorType = "sine", duration = 0.15, vol = 0.08): void {
  try {
    const ctx = getAudioContext();
    if (!ctx) return;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, ctx.currentTime);
    gain.gain.setValueAtTime(vol, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + duration);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + duration);
  } catch {
    // Audio playback error safely ignored
  }
}

export function playBuzzerSound(): void {
  playBeep(220, "sawtooth", 0.35, 0.12);
  setTimeout(() => playBeep(180, "sawtooth", 0.4, 0.15), 120);
}

export function playApprovalChord(): void {
  playBeep(523.25, "triangle", 0.4, 0.1); // C5
  setTimeout(() => playBeep(659.25, "triangle", 0.45, 0.1), 80); // E5
  setTimeout(() => playBeep(783.99, "triangle", 0.5, 0.1), 160); // G5
  setTimeout(() => playBeep(1046.5, "sine", 0.6, 0.12), 240); // C6
}

export function playShelfSuccessChime(): void {
  playBeep(659.25, "sine", 0.2, 0.08);
  setTimeout(() => playBeep(880.0, "triangle", 0.25, 0.1), 90);
  setTimeout(() => playBeep(1174.66, "sine", 0.35, 0.12), 180);
}

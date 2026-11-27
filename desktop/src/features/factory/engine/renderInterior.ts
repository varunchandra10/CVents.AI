import { InteractiveBounds, NeuralServerState, PowerTelemetry, SystemNetwork } from "./types";
import { drawCleanBadge } from "./drawBadges";
import { draw7SegmentDigit } from "./draw7Segment";
import { renderCuteBot } from "./renderCuteBot";

export interface InteriorBoundsRef {
  wifiBoxBounds: InteractiveBounds;
  neuralBoxBounds: InteractiveBounds;
  powerBoxBounds: InteractiveBounds;
}

export function drawFactoryInterior(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  time: number,
  _dt: number,
  systemNetwork: SystemNetwork,
  neuralServer: NeuralServerState,
  powerTelemetry: PowerTelemetry,
  isHoveringWifi: boolean,
  isHoveringNeural: boolean,
  isHoveringPower: boolean,
  atsScore: number,
  isAuditorStamping: boolean,
  factDoc: {
    visible: boolean;
    x: number;
    y: number;
    badge: string;
    docx: { visible: boolean; x: number; y: number };
    txt: { visible: boolean; x: number; y: number };
  },
  boundsRef: InteriorBoundsRef
): void {
  ctx.save();

  // 1. Industrial Back Wall with Multi-Zone Ambient Gradients
  const wallGrad = ctx.createLinearGradient(0, 0, 0, height);
  wallGrad.addColorStop(0, "#070b12");
  wallGrad.addColorStop(0.35, "#0b1324");
  wallGrad.addColorStop(0.7, "#151e32");
  wallGrad.addColorStop(1.0, "#080c14");
  ctx.fillStyle = wallGrad;
  ctx.fillRect(0, 0, width, height);

  // Heavy Structural Columns
  const numCols = 6;
  const colStep = width / numCols;
  for (let c = 0; c <= numCols; c++) {
    const cx = c * colStep;
    ctx.fillStyle = "#1e293b";
    ctx.fillRect(cx - 9, 0, 18, height);
    ctx.fillStyle = "#334155";
    ctx.fillRect(cx - 9, 0, 2, height);
    ctx.fillStyle = "#090d16";
    ctx.fillRect(cx + 7, 0, 2, height);

    // Column rivets
    ctx.fillStyle = "#64748b";
    for (let ry = 28; ry < height - 60; ry += 36) {
      ctx.fillRect(cx - 6, ry, 2, 2);
      ctx.fillRect(cx + 4, ry, 2, 2);
    }
  }

  // Overhead Structural Steel Trusses
  ctx.fillStyle = "#1e293b";
  ctx.fillRect(0, 32, width, 16);
  ctx.fillStyle = "#334155";
  ctx.fillRect(0, 32, width, 2);
  ctx.fillRect(0, 46, width, 2);

  // Yellow overhead gantry rail with safety hazard slashes
  ctx.fillStyle = "#facc15";
  ctx.fillRect(0, 48, width, 6);
  ctx.fillStyle = "#090d16";
  for (let hx = 0; hx < width; hx += 20) {
    ctx.fillRect(hx, 48, 8, 6);
  }

  // Overhead Central Facility Signboard: "CVents Factory"
  drawCleanBadge(ctx, Math.round(width / 2), 40, "CVents Factory", {
    bg: "#162032",
    border: "rgba(51, 65, 85, 0.7)",
    color: "#94a3b8",
    fontSize: 10,
    font: "bold 10px system-ui, -apple-system, BlinkMacSystemFont, sans-serif",
    padX: 12,
    padY: 3.5,
    radius: 4,
  });

  // WI-FI ACCESS POINT (Mounted on Column 2)
  const wifiColX = Math.round(width * (2 / 6));
  const wifiBoxY = 155;
  boundsRef.wifiBoxBounds = { x: wifiColX - 30, y: wifiBoxY - 45, w: 60, h: 75 };

  // Conduit pipe
  ctx.fillStyle = "#475569";
  ctx.fillRect(wifiColX - 2.5, 54, 5, wifiBoxY - 74);
  ctx.fillStyle = "#64748b";
  ctx.fillRect(wifiColX - 5, wifiBoxY - 22, 10, 4);

  // Mounting Plate
  ctx.fillStyle = "#1e293b";
  ctx.fillRect(wifiColX - 32, wifiBoxY - 14, 64, 28);
  ctx.strokeStyle = "#334155";
  ctx.lineWidth = 1;
  ctx.strokeRect(wifiColX - 32, wifiBoxY - 14, 64, 28);

  // Hex corner bolts
  ctx.fillStyle = "#94a3b8";
  ctx.fillRect(wifiColX - 30, wifiBoxY - 12, 3, 3);
  ctx.fillRect(wifiColX + 27, wifiBoxY - 12, 3, 3);
  ctx.fillRect(wifiColX - 30, wifiBoxY + 9, 3, 3);
  ctx.fillRect(wifiColX + 27, wifiBoxY + 9, 3, 3);

  // Dual Articulated Antennas
  const antLeftTipX = wifiColX - 25;
  const antLeftTipY = wifiBoxY - 48;
  const antRightTipX = wifiColX + 25;
  const antRightTipY = wifiBoxY - 48;

  ctx.strokeStyle = "#334155";
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(wifiColX - 16, wifiBoxY - 18);
  ctx.lineTo(antLeftTipX, antLeftTipY);
  ctx.moveTo(wifiColX + 16, wifiBoxY - 18);
  ctx.lineTo(antRightTipX, antRightTipY);
  ctx.stroke();

  // Antenna Glowing Status Tips
  const isOnline = systemNetwork.online;
  const tipColor = isOnline ? "#38bdf8" : "#ef4444";
  ctx.fillStyle = tipColor;
  ctx.beginPath();
  ctx.arc(antLeftTipX, antLeftTipY, 2.5, 0, Math.PI * 2);
  ctx.arc(antRightTipX, antRightTipY, 2.5, 0, Math.PI * 2);
  ctx.fill();

  // Concentric Radio Waves
  if (isOnline) {
    for (let w = 0; w < 3; w++) {
      const wPhase = (time * 0.0012 + w * 0.6) % 1.8;
      const wRadius = 14 + wPhase * 36;
      const wAlpha = Math.max(0, 0.4 * (1.0 - wPhase / 1.8));
      ctx.strokeStyle = `rgba(56, 189, 248, ${wAlpha.toFixed(3)})`;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(wifiColX, wifiBoxY - 22, wRadius, -Math.PI * 0.85, -Math.PI * 0.15);
      ctx.stroke();
    }
  }

  // Router Chassis
  ctx.fillStyle = "#090d16";
  ctx.beginPath();
  if (typeof ctx.roundRect === "function") {
    ctx.roundRect(wifiColX - 27, wifiBoxY - 18, 54, 36, 5);
  } else {
    ctx.rect(wifiColX - 27, wifiBoxY - 18, 54, 36);
  }
  ctx.fill();
  ctx.strokeStyle = isHoveringWifi ? "#38bdf8" : "#334155";
  ctx.lineWidth = isHoveringWifi ? 2 : 1.5;
  ctx.stroke();

  // Front LEDs
  ctx.fillStyle = "#10b981"; // PWR
  ctx.beginPath();
  ctx.arc(wifiColX + 4, wifiBoxY - 4, 1.5, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = isOnline ? "#10b981" : "#ef4444"; // WAN
  ctx.beginPath();
  ctx.arc(wifiColX + 10, wifiBoxY - 4, 1.5, 0, Math.PI * 2);
  ctx.fill();

  const wlanGlow = isOnline ? (Math.sin(time * 0.008) > 0 ? "#38bdf8" : "#0284c7") : "#475569";
  ctx.fillStyle = wlanGlow; // WLAN
  ctx.beginPath();
  ctx.arc(wifiColX + 16, wifiBoxY - 4, 1.5, 0, Math.PI * 2);
  ctx.fill();

  // Geometric Wi-Fi Symbol
  const wifiSymbolX = wifiColX - 11;
  const wifiSymbolY = wifiBoxY + 5;
  ctx.fillStyle = isOnline ? "#38bdf8" : "#ef4444";
  ctx.beginPath();
  ctx.arc(wifiSymbolX, wifiSymbolY, 1.5, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = isOnline ? "#38bdf8" : "#ef4444";
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.arc(wifiSymbolX, wifiSymbolY, 4.5, -Math.PI * 0.78, -Math.PI * 0.22);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(wifiSymbolX, wifiSymbolY, 8.0, -Math.PI * 0.78, -Math.PI * 0.22);
  ctx.stroke();

  // NEURAL COMPUTE SERVER RACK (Mounted on Column 3)
  const neuralColX = Math.round(width * (3 / 6));
  const neuralBoxY = 155;
  boundsRef.neuralBoxBounds = { x: neuralColX - 28, y: neuralBoxY - 45, w: 56, h: 75 };

  // Conduit pipe
  ctx.fillStyle = "#475569";
  ctx.fillRect(neuralColX - 2.5, 54, 5, neuralBoxY - 74);

  // Chassis
  ctx.fillStyle = "#0f172a";
  ctx.beginPath();
  if (typeof ctx.roundRect === "function") {
    ctx.roundRect(neuralColX - 25, neuralBoxY - 18, 50, 36, 4);
  } else {
    ctx.rect(neuralColX - 25, neuralBoxY - 18, 50, 36);
  }
  ctx.fill();
  ctx.strokeStyle = isHoveringNeural ? "#c084fc" : neuralServer.connected ? "#a855f7" : "#475569";
  ctx.lineWidth = isHoveringNeural ? 2 : 1.5;
  ctx.stroke();

  // Quantum core glow
  const aiGlow = Math.sin(time * 0.008) > 0;
  ctx.fillStyle = neuralServer.connected ? (aiGlow ? "#a855f7" : "#7c3aed") : aiGlow ? "#38bdf8" : "#0284c7";
  ctx.beginPath();
  ctx.arc(neuralColX - 8, neuralBoxY, 5, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "#ffffff";
  ctx.beginPath();
  ctx.arc(neuralColX - 8, neuralBoxY, 2, 0, Math.PI * 2);
  ctx.fill();

  // Bus LEDs
  for (let di = 0; di < 3; di++) {
    const busX = neuralColX + 6 + di * 5;
    const busLit = Math.sin(time * 0.015 + di * 1.5) > 0.1;
    ctx.fillStyle = busLit ? (neuralServer.connected ? "#c084fc" : "#38bdf8") : "#1e293b";
    ctx.fillRect(busX, neuralBoxY - 8, 2.5, 4);
    ctx.fillRect(busX, neuralBoxY - 1, 2.5, 4);
    ctx.fillRect(busX, neuralBoxY + 6, 2.5, 4);
  }

  // MAIN POWER SUBSTATION (Mounted on Column 4)
  const powerColX = Math.round(width * (4 / 6));
  const powerBoxY = 155;
  boundsRef.powerBoxBounds = { x: powerColX - 32, y: powerBoxY - 45, w: 64, h: 75 };

  // Conduit pipe
  ctx.fillStyle = "#475569";
  ctx.fillRect(powerColX - 2.5, 54, 5, powerBoxY - 74);

  // Chassis
  ctx.fillStyle = "#0c121e";
  ctx.beginPath();
  if (typeof ctx.roundRect === "function") {
    ctx.roundRect(powerColX - 28, powerBoxY - 20, 56, 40, 5);
  } else {
    ctx.rect(powerColX - 28, powerBoxY - 20, 56, 40);
  }
  ctx.fill();
  ctx.strokeStyle = isHoveringPower ? "#fbbf24" : powerTelemetry.acConnected ? "#10b981" : "#f59e0b";
  ctx.lineWidth = isHoveringPower ? 2 : 1.5;
  ctx.stroke();

  // Battery bar
  const batFillW = Math.round(26 * (powerTelemetry.batteryLevel / 100));
  ctx.fillStyle = "#1e293b";
  ctx.fillRect(powerColX - 14, powerBoxY - 6, 28, 8);
  ctx.fillStyle = powerTelemetry.acConnected ? "#10b981" : "#f59e0b";
  ctx.fillRect(powerColX - 13, powerBoxY - 5, batFillW, 6);

  // LOWER CONVEYOR BELT (Positioned comfortably at 80% + 30px)
  const floorY = Math.round(height * 0.8);
  const mainBeltY = floorY + 30;
  const upperBeltY = mainBeltY - 100;

  // Upper track
  const uTrackStart = Math.round(width * 0.58);
  const elevX = Math.round(width * 0.86);

  ctx.fillStyle = "#0f172a";
  ctx.fillRect(uTrackStart - 16, upperBeltY, elevX - uTrackStart + 36, 12);
  ctx.strokeStyle = "#334155";
  ctx.lineWidth = 1;
  ctx.strokeRect(uTrackStart - 16, upperBeltY, elevX - uTrackStart + 36, 12);

  // Hazard rails on upper track
  ctx.fillStyle = "#ef4444";
  ctx.fillRect(uTrackStart - 16, upperBeltY - 3, elevX - uTrackStart + 36, 3);

  // Vertical Lift Elevator Tube at Station 4
  ctx.fillStyle = "rgba(15, 23, 42, 0.8)";
  ctx.fillRect(elevX - 4, upperBeltY, 20, mainBeltY - upperBeltY);
  ctx.strokeStyle = "#f59e0b";
  ctx.lineWidth = 1.5;
  ctx.strokeRect(elevX - 4, upperBeltY, 20, mainBeltY - upperBeltY);

  // Downward Chute from Upper Track into Station 3's Intake Hopper
  ctx.fillStyle = "#1e293b";
  ctx.beginPath();
  ctx.moveTo(uTrackStart - 14, upperBeltY + 12);
  ctx.lineTo(uTrackStart - 4, upperBeltY + 12);
  ctx.lineTo(uTrackStart - 4, mainBeltY - 14);
  ctx.lineTo(uTrackStart - 14, mainBeltY - 14);
  ctx.closePath();
  ctx.fill();
  ctx.strokeStyle = "#34d399";
  ctx.stroke();

  // MAIN BELT (Bottom)
  ctx.fillStyle = "#0f172a";
  ctx.fillRect(0, mainBeltY, width, 24);
  ctx.strokeStyle = "#334155";
  ctx.lineWidth = 1.5;
  ctx.strokeRect(0, mainBeltY, width, 24);

  // Main belt yellow hazard edges
  ctx.fillStyle = "#facc15";
  ctx.fillRect(0, mainBeltY - 6, width, 3);
  ctx.fillRect(0, mainBeltY + 28, width, 3);
  ctx.fillStyle = "#090d16";
  for (let hx = 0; hx < width; hx += 16) {
    ctx.fillRect(hx, mainBeltY - 6, 8, 3);
    ctx.fillRect(hx, mainBeltY + 28, 8, 3);
  }

  // Left Intake Chute
  ctx.fillStyle = "#0284c7";
  ctx.fillRect(0, mainBeltY - 24, 46, 50);
  ctx.strokeStyle = "#38bdf8";
  ctx.lineWidth = 2;
  ctx.strokeRect(0, mainBeltY - 24, 46, 50);
  ctx.fillStyle = "#38bdf8";
  ctx.fillRect(36, mainBeltY - 18, 6, 38);

  // Clean Interior Intake Chute Label: "i/p box"
  drawCleanBadge(ctx, 23, mainBeltY - 32, "i/p box", {
    bg: "rgba(15, 23, 42, 0.88)",
    border: "rgba(56, 189, 248, 0.5)",
    color: "#38bdf8",
    dotColor: "#38bdf8",
    fontSize: 8,
  });

  // Right Output Chute
  ctx.fillStyle = "#10b981";
  ctx.fillRect(width - 46, mainBeltY - 24, 46, 50);
  ctx.strokeStyle = "#34d399";
  ctx.lineWidth = 2;
  ctx.strokeRect(width - 46, mainBeltY - 24, 46, 50);
  ctx.fillStyle = "#34d399";
  ctx.fillRect(width - 42, mainBeltY - 18, 6, 38);

  // Clean Interior Output Chute Label: "o/p box"
  drawCleanBadge(ctx, width - 23, mainBeltY - 32, "o/p box", {
    bg: "rgba(15, 23, 42, 0.88)",
    border: "rgba(52, 211, 153, 0.5)",
    color: "#34d399",
    dotColor: "#10b981",
    fontSize: 8,
  });

  // 4 CUTE AGENT BOT STATIONS
  const s1X = Math.round(width * 0.16);
  const s2X = Math.round(width * 0.38);
  const s3X = Math.round(width * 0.62);
  const s4X = Math.round(width * 0.84);
  const sY = mainBeltY - 30;

  // Station 1: PARSER BOT (Cyan)
  drawCleanBadge(ctx, s1X, mainBeltY - 118, "PARSER BOT", {
    bg: "rgba(15, 23, 42, 0.88)",
    border: "rgba(56, 189, 248, 0.6)",
    color: "#7dd3fc",
    dotColor: "#38bdf8",
    fontSize: 9,
  });

  // Console HUD
  const hud1X = s1X - 32;
  const hud1Y = sY - 78;
  ctx.fillStyle = "#0f172a";
  ctx.beginPath();
  if (typeof ctx.roundRect === "function") {
    ctx.roundRect(hud1X, hud1Y, 64, 46, 6);
  } else {
    ctx.rect(hud1X, hud1Y, 64, 46);
  }
  ctx.fill();
  ctx.strokeStyle = "#38bdf8";
  ctx.lineWidth = 1.5;
  ctx.stroke();

  // HUD screen code lines
  ctx.fillStyle = "#38bdf8";
  ctx.fillRect(hud1X + 4, hud1Y + 3, 56, 3);
  ctx.fillStyle = "#0ea5e9";
  ctx.fillRect(hud1X + 6, hud1Y + 10, 8, 5);
  ctx.fillRect(hud1X + 18, hud1Y + 11, 40, 3);
  ctx.fillRect(hud1X + 6, hud1Y + 21, 8, 5);
  ctx.fillRect(hud1X + 18, hud1Y + 22, 32, 3);

  // Render Bot 1
  const bot1 = renderCuteBot(ctx, s1X, sY, time, {
    bodyColor: "#0284c7",
    bodyDark: "#0369a1",
    bellyColor: "#e0f2fe",
    accentColor: "#38bdf8",
    eyeColor: "#38bdf8",
    seed: 1.0,
  });

  // Scanner wand
  const wandAngle = Math.sin(time * 0.007) * 0.25;
  ctx.save();
  ctx.translate(s1X + 10, bot1.curY + 6);
  ctx.rotate(wandAngle);
  ctx.fillStyle = "#64748b";
  ctx.fillRect(0, -2, 10, 4);
  ctx.fillStyle = "#0284c7";
  ctx.fillRect(10, -4, 6, 8);
  ctx.fillStyle = "#38bdf8";
  ctx.fillRect(14, -2, 2, 4);
  ctx.restore();

  // Station 2: RETRIEVER BOT (Violet)
  drawCleanBadge(ctx, s2X, mainBeltY - 118, "RETRIEVER BOT", {
    bg: "rgba(15, 23, 42, 0.88)",
    border: "rgba(192, 132, 252, 0.6)",
    color: "#d8b4fe",
    dotColor: "#c084fc",
    fontSize: 9,
  });

  // Vector DB Tower
  const towerX = s2X - 32;
  const towerY = sY - 80;
  ctx.fillStyle = "#0f172a";
  ctx.beginPath();
  if (typeof ctx.roundRect === "function") {
    ctx.roundRect(towerX, towerY, 64, 48, 6);
  } else {
    ctx.rect(towerX, towerY, 64, 48);
  }
  ctx.fill();
  ctx.strokeStyle = "#a855f7";
  ctx.lineWidth = 1.5;
  ctx.stroke();

  // Render Bot 2
  renderCuteBot(ctx, s2X, sY, time, {
    bodyColor: "#7c3aed",
    bodyDark: "#5b21b6",
    bellyColor: "#f5f3ff",
    accentColor: "#c084fc",
    eyeColor: "#c084fc",
    seed: 2.5,
  });

  // Station 3: ARCHITECT BOT (Emerald)
  drawCleanBadge(ctx, s3X, mainBeltY - 118, "ARCHITECT BOT", {
    bg: "rgba(15, 23, 42, 0.88)",
    border: "rgba(52, 211, 153, 0.6)",
    color: "#6ee7b7",
    dotColor: "#34d399",
    fontSize: 9,
  });

  // Anti-AI Filter capsule
  const filterX = s3X - 36;
  const filterY = sY - 58;
  ctx.fillStyle = "rgba(6, 78, 59, 0.9)";
  ctx.beginPath();
  if (typeof ctx.roundRect === "function") {
    ctx.roundRect(filterX, filterY, 28, 46, 6);
  } else {
    ctx.rect(filterX, filterY, 28, 46);
  }
  ctx.fill();
  ctx.strokeStyle = "#34d399";
  ctx.stroke();

  // Drafting tablet
  const tabX = s3X + 8;
  const tabY = sY - 58;
  ctx.fillStyle = "rgba(15, 23, 42, 0.9)";
  ctx.beginPath();
  if (typeof ctx.roundRect === "function") {
    ctx.roundRect(tabX, tabY, 30, 46, 6);
  } else {
    ctx.rect(tabX, tabY, 30, 46);
  }
  ctx.fill();
  ctx.strokeStyle = "#10b981";
  ctx.stroke();

  // Render Bot 3
  const bot3 = renderCuteBot(ctx, s3X, sY, time, {
    bodyColor: "#059669",
    bodyDark: "#064e3b",
    bellyColor: "#ecfdf5",
    accentColor: "#34d399",
    eyeColor: "#34d399",
    seed: 4.0,
  });

  // Stylus
  const stylusTap = Math.sin(time * 0.02) * 2;
  ctx.fillStyle = "#10b981";
  ctx.fillRect(s3X + 11, bot3.curY + 5 + stylusTap, 9, 2.5);

  // Station 4: AUDITOR BOT (Amber)
  const meterW = 76;
  const meterH = 38;
  const meterX = s4X - 48;
  const meterY = sY - 70;

  drawCleanBadge(ctx, meterX + meterW / 2, mainBeltY - 118, "AUDITOR BOT", {
    bg: "rgba(15, 23, 42, 0.88)",
    border: "rgba(251, 191, 36, 0.6)",
    color: "#fde68a",
    dotColor: "#fbbf24",
    fontSize: 9,
  });

  // 7-Segment Digital Meter Panel
  ctx.fillStyle = "#020617";
  ctx.beginPath();
  if (typeof ctx.roundRect === "function") {
    ctx.roundRect(meterX, meterY, meterW, meterH, 6);
  } else {
    ctx.rect(meterX, meterY, meterW, meterH);
  }
  ctx.fill();
  ctx.strokeStyle = "#f59e0b";
  ctx.lineWidth = 2;
  ctx.stroke();

  // Digits
  let d1 = "-";
  let d2 = "-";
  let scoreColor = "#fbbf24";

  if (atsScore > 0) {
    const scoreStr = String(Math.round(atsScore)).padStart(2, "0");
    d1 = scoreStr[0];
    d2 = scoreStr[1];
    if (atsScore >= 90) {
      scoreColor = "#10b981";
    } else if (atsScore >= 80) {
      scoreColor = "#fbbf24";
    } else {
      scoreColor = "#ef4444";
    }
  }

  draw7SegmentDigit(ctx, meterX + 10, meterY + 11, d1, scoreColor, 0.95);
  draw7SegmentDigit(ctx, meterX + 28, meterY + 11, d2, scoreColor, 0.95);

  // % Sign
  const pctX = meterX + 48;
  const pctY = meterY + 11;
  ctx.fillStyle = "#fbbf24";
  ctx.fillRect(pctX + 2, pctY + 2, 4, 4);
  ctx.beginPath();
  ctx.moveTo(pctX + 12, pctY + 1);
  ctx.lineTo(pctX + 3, pctY + 15);
  ctx.strokeStyle = "#fbbf24";
  ctx.lineWidth = 1.8;
  ctx.stroke();
  ctx.fillRect(pctX + 9, pctY + 11, 4, 4);

  // Render Bot 4
  const bot4 = renderCuteBot(ctx, s4X - 10, sY, time, {
    bodyColor: "#d97706",
    bodyDark: "#92400e",
    bellyColor: "#fef3c7",
    accentColor: "#fbbf24",
    eyeColor: "#fbbf24",
    seed: 5.5,
  });

  // Stamp in hand
  const stampY = isAuditorStamping ? bot4.curY + 12 : bot4.curY + 5;
  ctx.fillStyle = "#f59e0b";
  ctx.fillRect(s4X - 22, stampY, 7, 10);
  ctx.fillStyle = "#ef4444";
  ctx.fillRect(s4X - 24, stampY + 10, 11, 3);

  // DOCUMENTS ON CONVEYOR
  if (factDoc.visible) {
    if (factDoc.badge === "SPLIT_ARTIFACTS") {
      if (factDoc.docx.visible) {
        ctx.fillStyle = "#ffffff";
        ctx.fillRect(factDoc.docx.x, factDoc.docx.y, 20, 14);
        ctx.fillStyle = "#2563eb";
        ctx.fillRect(factDoc.docx.x, factDoc.docx.y, 4, 14);
      }
      if (factDoc.txt.visible) {
        ctx.fillStyle = "#f8fafc";
        ctx.fillRect(factDoc.txt.x, factDoc.txt.y, 20, 14);
        ctx.fillStyle = "#f59e0b";
        ctx.fillRect(factDoc.txt.x, factDoc.txt.y, 20, 3);
      }
    } else {
      ctx.fillStyle = "#f8fafc";
      ctx.fillRect(factDoc.x, factDoc.y, 20, 14);
      ctx.strokeStyle = "#0284c7";
      ctx.lineWidth = 1;
      ctx.strokeRect(factDoc.x, factDoc.y, 20, 14);

      ctx.fillStyle = "#38bdf8";
      ctx.fillRect(factDoc.x + 3, factDoc.y + 3, 14, 2);
      ctx.fillRect(factDoc.x + 3, factDoc.y + 7, 10, 2);
    }
  }

  ctx.restore();
}

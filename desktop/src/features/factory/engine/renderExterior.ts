import { AtmosphericWeights, DeliveryState, FactoryLayout } from "./types";
import { drawCleanBadge } from "./drawBadges";

export function getFactoryLayout(width: number, _height: number, groundY: number): FactoryLayout & {
  plinthH: number;
  gateX: number;
  gateY: number;
  gateW: number;
  gateH: number;
  inBoxX: number;
  inBoxY: number;
  inBoxW: number;
  inBoxH: number;
  slotX: number;
  slotY: number;
  slotW: number;
  slotH: number;
  outBoxX: number;
  outBoxY: number;
  outBoxW: number;
  outBoxH: number;
  trayX: number;
  trayY: number;
  trayW: number;
  trayH: number;
} {
  const fw = Math.round(Math.min(width * 0.4, 440));
  const fh = Math.round(fw * 0.54);
  const sideDepth = 30;
  const plinthH = 14;

  const rackW = 92;
  const rackH = 80;
  const deskW = 100;
  const deskH = 44;
  const rackToDeskGap = 24;

  const deskToFactoryGap = Math.round(Math.min(150, Math.max(110, width * 0.11)));
  const activeSceneW = rackW + rackToDeskGap + deskW + deskToFactoryGap + fw + sideDepth;
  const spareW = Math.max(30, width - activeSceneW);

  const leftMargin = Math.round(Math.max(34, spareW * 0.32));
  const rackX = leftMargin;
  const deskX = rackX + rackW + rackToDeskGap;
  const fx = deskX + deskW + deskToFactoryGap;
  const fy = groundY - fh;

  const gateW = Math.round(fw * 0.28);
  const gateH = Math.round(fh * 0.44);
  const gateX = fx + Math.round((fw - gateW) / 2);
  const gateY = groundY - plinthH - gateH;

  const inBoxW = 34;
  const inBoxH = 46;
  const inBoxX = gateX - inBoxW - 14;
  const inBoxY = gateY + Math.round(gateH * 0.32);

  const slotW = inBoxW - 12;
  const slotH = 5;
  const slotX = inBoxX + 6;
  const slotY = inBoxY + 10;

  const outBoxW = 34;
  const outBoxH = 46;
  const outBoxX = gateX + gateW + 14;
  const outBoxY = gateY + Math.round(gateH * 0.32);
  const trayW = outBoxW - 12;
  const trayH = 12;
  const trayX = outBoxX + 6;
  const trayY = outBoxY + 10;

  const inBoxWaitX = inBoxX - 16;
  const outBoxPickX = outBoxX + 6;
  const deskSeatX = deskX + Math.round(deskW * 0.46);
  const shelfTargetX = rackX + rackW / 2 + 10;

  return {
    fw,
    fh,
    sideDepth,
    fx,
    fy,
    plinthH,
    gateX,
    gateY,
    gateW,
    gateH,
    inBoxX,
    inBoxY,
    inBoxW,
    inBoxH,
    slotX,
    slotY,
    slotW,
    slotH,
    outBoxX,
    outBoxY,
    outBoxW,
    outBoxH,
    trayX,
    trayY,
    trayW,
    trayH,
    rackX,
    rackW,
    rackH,
    deskX,
    deskW,
    deskH,
    deskSeatX,
    inBoxWaitX,
    outBoxPickX,
    shelfTargetX,
  };
}

export function drawWordDocPacket(ctx: CanvasRenderingContext2D, px: number, py: number): void {
  ctx.save();
  ctx.fillStyle = "rgba(15, 23, 42, 0.3)";
  ctx.fillRect(px - 1, py + 1, 14, 11);

  ctx.fillStyle = "#ffffff";
  ctx.fillRect(px, py, 13, 10);
  ctx.strokeStyle = "#cbd5e1";
  ctx.lineWidth = 1;
  ctx.strokeRect(px, py, 13, 10);

  ctx.fillStyle = "#2563eb";
  ctx.fillRect(px, py, 3.5, 10);

  ctx.fillStyle = "#3b82f6";
  ctx.fillRect(px + 4.5, py + 2, 7, 1.5);
  ctx.fillRect(px + 4.5, py + 4.5, 5.5, 1.5);
  ctx.fillRect(px + 4.5, py + 7, 6, 1.5);
  ctx.restore();
}

export function drawTextReportPacket(ctx: CanvasRenderingContext2D, px: number, py: number): void {
  ctx.save();
  ctx.fillStyle = "rgba(15, 23, 42, 0.3)";
  ctx.fillRect(px - 1, py + 1, 14, 11);

  ctx.fillStyle = "#f8fafc";
  ctx.fillRect(px, py, 13, 10);
  ctx.strokeStyle = "#94a3b8";
  ctx.lineWidth = 1;
  ctx.strokeRect(px, py, 13, 10);

  ctx.fillStyle = "#f59e0b";
  ctx.fillRect(px, py, 13, 2.5);

  ctx.fillStyle = "#64748b";
  ctx.fillRect(px + 2, py + 4, 9, 1.2);
  ctx.fillRect(px + 2, py + 6, 7, 1.2);
  ctx.fillRect(px + 2, py + 8, 8, 1.2);
  ctx.restore();
}

export function drawPixelatedWordIcon(ctx: CanvasRenderingContext2D, px: number, py: number, time: number): void {
  ctx.save();
  ctx.fillStyle = "rgba(15, 23, 42, 0.4)";
  ctx.fillRect(px + 2, py + 2, 22, 28);

  ctx.fillStyle = "#2563eb";
  ctx.fillRect(px, py, 22, 28);
  ctx.strokeStyle = "#1d4ed8";
  ctx.lineWidth = 1.5;
  ctx.strokeRect(px, py, 22, 28);

  ctx.fillStyle = "#93c5fd";
  ctx.beginPath();
  ctx.moveTo(px + 15, py);
  ctx.lineTo(px + 22, py + 7);
  ctx.lineTo(px + 15, py + 7);
  ctx.closePath();
  ctx.fill();

  ctx.fillStyle = "#ffffff";
  ctx.fillRect(px + 4, py + 8, 3, 13);
  ctx.fillRect(px + 7, py + 18, 2, 3);
  ctx.fillRect(px + 9, py + 14, 3, 7);
  ctx.fillRect(px + 12, py + 18, 2, 3);
  ctx.fillRect(px + 14, py + 8, 3, 13);

  ctx.fillStyle = "#1e40af";
  ctx.fillRect(px + 2, py + 23, 18, 3);

  const sheen = Math.sin(time * 0.005) * 0.3 + 0.3;
  ctx.fillStyle = `rgba(255, 255, 255, ${sheen})`;
  ctx.fillRect(px + 1, py + 1, 20, 2);
  ctx.restore();
}

export function drawPixelatedTextIcon(ctx: CanvasRenderingContext2D, px: number, py: number, time: number): void {
  ctx.save();
  ctx.fillStyle = "rgba(15, 23, 42, 0.4)";
  ctx.fillRect(px + 2, py + 2, 22, 28);

  ctx.fillStyle = "#f8fafc";
  ctx.fillRect(px, py, 22, 28);
  ctx.strokeStyle = "#94a3b8";
  ctx.lineWidth = 1.5;
  ctx.strokeRect(px, py, 22, 28);

  ctx.fillStyle = "#f59e0b";
  ctx.fillRect(px, py, 22, 5);

  ctx.fillStyle = "#64748b";
  ctx.fillRect(px + 3, py + 8, 16, 2);
  ctx.fillRect(px + 3, py + 12, 13, 2);
  ctx.fillRect(px + 3, py + 16, 15, 2);
  ctx.fillRect(px + 3, py + 20, 10, 2);

  ctx.fillStyle = "#10b981";
  ctx.fillRect(px + 3, py + 24, 6, 2);

  const sheen = Math.sin(time * 0.005 + 1) * 0.3 + 0.3;
  ctx.fillStyle = `rgba(255, 255, 255, ${sheen})`;
  ctx.fillRect(px + 1, py + 1, 20, 1.5);
  ctx.restore();
}

export function drawWoodenRack(
  ctx: CanvasRenderingContext2D,
  time: number,
  groundY: number,
  fact: ReturnType<typeof getFactoryLayout>,
  shelfHasDocs: boolean
): void {
  const rw = fact.rackW;
  const rh = fact.rackH;
  const rx = fact.rackX;
  const ry = groundY - rh;
  const sideDepth = 14;
  const rearOffsetY = 7;
  const wallThick = 5;

  ctx.save();
  ctx.fillStyle = "rgba(15, 23, 42, 0.24)";
  ctx.beginPath();
  ctx.ellipse(rx + rw / 2 + 5, groundY + 3, rw * 0.54, 5, 0, 0, Math.PI * 2);
  ctx.fill();

  // Exterior right side panel
  ctx.fillStyle = "#4a1d04";
  ctx.beginPath();
  ctx.moveTo(rx + rw, ry);
  ctx.lineTo(rx + rw + sideDepth, ry - rearOffsetY);
  ctx.lineTo(rx + rw + sideDepth, groundY - rearOffsetY);
  ctx.lineTo(rx + rw, groundY);
  ctx.closePath();
  ctx.fill();

  // Vertical wood grain
  ctx.strokeStyle = "#381402";
  ctx.lineWidth = 1;
  for (let s = 1; s <= 3; s++) {
    const t = s / 4;
    const sx = rx + rw + t * sideDepth;
    const sTopY = ry - t * rearOffsetY;
    const sBotY = groundY - t * rearOffsetY;
    ctx.beginPath();
    ctx.moveTo(sx, sTopY);
    ctx.lineTo(sx, sBotY);
    ctx.stroke();
  }

  // Top roof panel
  ctx.fillStyle = "#854d0e";
  ctx.beginPath();
  ctx.moveTo(rx, ry);
  ctx.lineTo(rx + sideDepth, ry - rearOffsetY);
  ctx.lineTo(rx + rw + sideDepth, ry - rearOffsetY);
  ctx.lineTo(rx + rw, ry);
  ctx.closePath();
  ctx.fill();

  // Back panel
  ctx.fillStyle = "#2e1202";
  ctx.fillRect(rx + wallThick, ry + wallThick, rw - wallThick * 2, rh - wallThick);

  // Left solid panel
  ctx.fillStyle = "#9a3412";
  ctx.fillRect(rx, ry, wallThick, rh);

  // Right solid panel
  ctx.fillStyle = "#782205";
  ctx.fillRect(rx + rw - wallThick, ry, wallThick, rh);

  // Shelf dividers
  const inLeft = rx + wallThick;
  const inRight = rx + rw - wallThick;
  const inW = inRight - inLeft;
  const shelfThick = 6;
  const s1Y = groundY - Math.round(rh * 0.38);
  const s2Y = groundY - Math.round(rh * 0.72);

  ctx.fillStyle = "#b45309";
  ctx.fillRect(inLeft, s1Y, inW, shelfThick);
  ctx.fillRect(inLeft, s2Y, inW, shelfThick);

  // Delivered documents on shelf
  if (shelfHasDocs) {
    const glowAlpha = 0.22 + Math.sin(time * 0.005) * 0.12;
    ctx.fillStyle = `rgba(16, 185, 129, ${glowAlpha})`;
    ctx.fillRect(inLeft + 10, s2Y - 24, 66, 24);

    drawPixelatedWordIcon(ctx, inLeft + 14, s2Y - 22, time);
    drawPixelatedTextIcon(ctx, inLeft + 42, s2Y - 22, time);

    ctx.fillStyle = "#10b981";
    ctx.fillRect(inLeft + 68, s2Y - 18, 5, 5);
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(inLeft + 69.5, s2Y - 16.5, 2, 2);
  }

  // Clean Wooden Rack Label: "local disk"
  drawCleanBadge(ctx, rx + rw / 2, ry - rearOffsetY - 12, "local disk", {
    bg: "rgba(15, 23, 42, 0.88)",
    border: "rgba(148, 163, 184, 0.4)",
    color: "#cbd5e1",
    dotColor: "#10b981",
    fontSize: 8.5,
  });

  ctx.restore();
}

export function drawInputAgent(
  ctx: CanvasRenderingContext2D,
  time: number,
  groundY: number,
  fact: ReturnType<typeof getFactoryLayout>,
  deliveryState: DeliveryState,
  deliveryTimer: number,
  deliveryDuration: number,
  curWalkerX: number,
  shelfHasDocs: boolean,
  carryingDoc: boolean
): void {
  const deskX = fact.deskX;
  const deskW = fact.deskW;
  const deskH = fact.deskH;
  const deskY = groundY - deskH;
  const deskAgentX = fact.deskSeatX;
  const deskAgentY = deskY - 14;

  const breath = Math.sin(time * 0.0035) * 1.5;

  ctx.save();
  let agentLabelX: number | null = null;
  let agentLabelY: number | null = null;

  // Ground shadows
  ctx.fillStyle = "rgba(15, 23, 42, 0.24)";
  ctx.beginPath();
  ctx.ellipse(deskX + deskW / 2 + 4, groundY + 3, deskW * 0.54, 5, 0, 0, Math.PI * 2);
  ctx.fill();

  ctx.beginPath();
  ctx.ellipse(deskAgentX, groundY + 2, 14, 4, 0, 0, Math.PI * 2);
  ctx.fill();

  // Chair
  const chairBackY = deskAgentY - 26;
  ctx.fillStyle = "#1e293b";
  ctx.fillRect(deskAgentX - 13, chairBackY, 26, 24);
  ctx.fillStyle = "#334155";
  ctx.fillRect(deskAgentX - 13, chairBackY, 26, 2.5);
  ctx.fillRect(deskAgentX - 13, chairBackY, 2.5, 24);

  // Seated Agent
  if (deliveryState === "IDLE" || deliveryState === "PICKUP" || deliveryState === "SIT_DOWN") {
    const curAgentY = deskAgentY;
    let liftY = 0;
    if (deliveryState === "PICKUP") {
      const p = Math.min(deliveryTimer / deliveryDuration, 1.0);
      liftY = -Math.sin(p * Math.PI) * 5;
    } else if (deliveryState === "SIT_DOWN") {
      const p = Math.min(deliveryTimer / deliveryDuration, 1.0);
      liftY = -(1.0 - p) * 5;
    }

    const torsoY = curAgentY - 14 + breath + liftY;
    ctx.fillStyle = "#0284c7";
    ctx.fillRect(deskAgentX - 12, torsoY, 24, 22);
    ctx.fillStyle = "#38bdf8";
    ctx.fillRect(deskAgentX - 12, torsoY, 2.5, 22);
    ctx.fillRect(deskAgentX - 12, torsoY, 24, 2.5);

    // Head
    const headY = torsoY - 17;
    agentLabelX = deskAgentX;
    agentLabelY = headY - 18;

    ctx.fillStyle = "#0369a1";
    ctx.fillRect(deskAgentX - 10, headY, 20, 17);
    ctx.fillStyle = "#38bdf8";
    ctx.fillRect(deskAgentX - 10, headY, 20, 2);
    ctx.fillRect(deskAgentX - 10, headY, 2, 17);

    // Visor
    ctx.fillStyle = "#090d16";
    ctx.fillRect(deskAgentX - 8, headY + 4, 16, 9);
    ctx.fillStyle = "#38bdf8";
    ctx.fillRect(deskAgentX - 7, headY + 6, 4, 4);
    ctx.fillRect(deskAgentX - 1, headY + 6, 4, 4);

    // Antenna
    ctx.fillStyle = "#64748b";
    ctx.fillRect(deskAgentX - 1.5, headY - 8, 3, 8);
    ctx.fillStyle = "#38bdf8";
    ctx.fillRect(deskAgentX - 3, headY - 12, 6, 4);
  }

  // Desk Front
  ctx.fillStyle = "#78350f";
  ctx.fillRect(deskX, deskY, deskW, deskH);
  ctx.fillStyle = "#92400e";
  ctx.fillRect(deskX, deskY, deskW, 4);
  ctx.fillStyle = "#451a03";
  ctx.fillRect(deskX, deskY + 4, 4, deskH - 4);
  ctx.fillRect(deskX + deskW - 4, deskY + 4, 4, deskH - 4);

  // Computer Terminal on desk
  const monX = deskX + 22;
  const monY = deskY - 26;
  ctx.fillStyle = "#0f172a";
  ctx.fillRect(monX, monY, 34, 22);
  ctx.strokeStyle = "#38bdf8";
  ctx.lineWidth = 1;
  ctx.strokeRect(monX, monY, 34, 22);
  ctx.fillStyle = "#38bdf8";
  ctx.fillRect(monX + 4, monY + 4, 26, 14);

  // Keyboard
  ctx.fillStyle = "#1e293b";
  ctx.fillRect(monX + 2, deskY - 4, 30, 4);

  // Active Walker Agent across meadow
  const isActiveWalker = deliveryState !== "IDLE" && deliveryState !== "PICKUP" && deliveryState !== "SIT_DOWN";
  if (isActiveWalker) {
    const curX = curWalkerX;
    const aTorsoY = groundY - 44;
    const aHeadY = aTorsoY - 17;
    agentLabelX = curX;
    agentLabelY = aHeadY - 18;

    // Torso
    ctx.fillStyle = "#0284c7";
    ctx.fillRect(curX - 10, aTorsoY, 20, 20);

    // Head
    ctx.fillStyle = "#0369a1";
    ctx.fillRect(curX - 9, aHeadY, 18, 16);
    ctx.fillStyle = "#090d16";
    ctx.fillRect(curX - 7, aHeadY + 4, 14, 8);
    ctx.fillStyle = "#38bdf8";
    ctx.fillRect(curX - 6, aHeadY + 5, 4, 4);
    ctx.fillRect(curX - 1, aHeadY + 5, 4, 4);

    // Antenna
    ctx.fillStyle = "#64748b";
    ctx.fillRect(curX - 1.5, aHeadY - 7, 3, 7);
    ctx.fillStyle = "#38bdf8";
    ctx.fillRect(curX - 2.5, aHeadY - 10, 5, 3);

    // Carried Document
    if (carryingDoc) {
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(curX + 6, aTorsoY + 4, 12, 10);
      ctx.fillStyle = "#38bdf8";
      ctx.fillRect(curX + 8, aTorsoY + 6, 8, 2);
    } else if (shelfHasDocs && deliveryState === "WALK_TO_SHELF") {
      drawWordDocPacket(ctx, curX - 6, aTorsoY + 4);
      drawTextReportPacket(ctx, curX + 6, aTorsoY + 4);
    }
  }

  // Dynamic "agent - 1" Label Badge
  if (agentLabelX !== null && agentLabelY !== null) {
    drawCleanBadge(ctx, agentLabelX, agentLabelY, "agent - 1", {
      bg: "rgba(15, 23, 42, 0.88)",
      border: "rgba(56, 189, 248, 0.45)",
      color: "#7dd3fc",
      dotColor: "#38bdf8",
      fontSize: 8.5,
    });
  }

  ctx.restore();
}

export function drawFactory(
  ctx: CanvasRenderingContext2D,
  time: number,
  groundY: number,
  fact: ReturnType<typeof getFactoryLayout>,
  shutterRollProgress: number,
  _slotGlowTime: number,
  outBoxHasDocs: boolean,
  atm: AtmosphericWeights
): void {
  const fw = fact.fw;
  const fh = fact.fh;
  const sideDepth = fact.sideDepth;
  const fx = fact.fx;
  const fy = fact.fy;
  const plinthH = fact.plinthH;

  ctx.save();
  // Soft Ground Shadow
  ctx.fillStyle = "rgba(15, 23, 42, 0.25)";
  ctx.beginPath();
  ctx.ellipse(fx + fw / 2 + 10, groundY + 8, fw * 0.56, 12, 0, 0, Math.PI * 2);
  ctx.fill();

  // Foundation Plinth
  ctx.fillStyle = "#1e293b";
  ctx.fillRect(fx - 8, groundY - plinthH, fw + 16, plinthH + 2);
  ctx.strokeStyle = "#0f172a";
  ctx.lineWidth = 1;
  ctx.strokeRect(fx - 8, groundY - plinthH, fw + 16, plinthH + 2);

  // 2.5D Shaded Side Wall
  ctx.fillStyle = "#111827";
  ctx.beginPath();
  ctx.moveTo(fx + fw, fy);
  ctx.lineTo(fx + fw + sideDepth, fy - 14);
  ctx.lineTo(fx + fw + sideDepth, groundY - plinthH - 12);
  ctx.lineTo(fx + fw, groundY - plinthH);
  ctx.closePath();
  ctx.fill();

  // Main Front Facade
  ctx.fillStyle = "#1e293b";
  ctx.fillRect(fx, fy, fw, fh - plinthH);
  ctx.strokeStyle = "#334155";
  ctx.lineWidth = 1.5;
  ctx.strokeRect(fx, fy, fw, fh - plinthH);

  // Shutter Gate
  const gateW = fact.gateW;
  const gateH = fact.gateH;
  const gateX = fact.gateX;
  const gateY = fact.gateY;

  ctx.fillStyle = "#0f172a";
  ctx.fillRect(gateX - 6, gateY - 6, gateW + 12, gateH + 6);
  ctx.strokeStyle = "#334155";
  ctx.strokeRect(gateX - 6, gateY - 6, gateW + 12, gateH + 6);

  ctx.fillStyle = "#1e293b";
  ctx.fillRect(gateX, gateY, gateW, gateH);

  const shutterRollH = gateH * (1.0 - shutterRollProgress);
  ctx.fillStyle = "#334155";
  for (let gy = gateY + 4; gy < gateY + shutterRollH - 4; gy += 6) {
    ctx.fillRect(gateX + 2, gy, gateW - 4, 3);
  }

  // Hazard Stripes on Gate Threshold
  const stripeW = 8;
  ctx.save();
  ctx.beginPath();
  ctx.rect(gateX - 6, groundY - plinthH - 5, gateW + 12, 5);
  ctx.clip();
  for (let sx = gateX - 20; sx < gateX + gateW + 20; sx += stripeW * 2) {
    ctx.fillStyle = "#facc15";
    ctx.fillRect(sx, groundY - plinthH - 5, stripeW, 5);
    ctx.fillStyle = "#0f172a";
    ctx.fillRect(sx + stripeW, groundY - plinthH - 5, stripeW, 5);
  }
  ctx.restore();

  // BLUE INPUT BOX (Left of Shutter)
  const inBoxX = fact.inBoxX;
  const inBoxY = fact.inBoxY;
  const inBoxW = fact.inBoxW;
  const inBoxH = fact.inBoxH;

  ctx.fillStyle = "#0284c7";
  ctx.fillRect(inBoxX, inBoxY, inBoxW, inBoxH);
  ctx.strokeStyle = "#0f172a";
  ctx.lineWidth = 1.5;
  ctx.strokeRect(inBoxX, inBoxY, inBoxW, inBoxH);
  ctx.fillStyle = "#38bdf8";
  ctx.fillRect(inBoxX + 1, inBoxY + 1, inBoxW - 2, 4);

  // Drop Slot
  ctx.fillStyle = "#090d16";
  ctx.fillRect(inBoxX + 6, inBoxY + 10, inBoxW - 12, 5);
  ctx.strokeStyle = "#38bdf8";
  ctx.lineWidth = 1;
  ctx.strokeRect(inBoxX + 6, inBoxY + 10, inBoxW - 12, 5);

  // Clean Exterior "i/p box" Label
  drawCleanBadge(ctx, inBoxX + inBoxW / 2, inBoxY - 9, "i/p box", {
    bg: "rgba(15, 23, 42, 0.88)",
    border: "rgba(56, 189, 248, 0.5)",
    color: "#38bdf8",
    dotColor: "#38bdf8",
    fontSize: 8.5,
  });

  // GREEN OUTPUT BOX (Right of Shutter)
  const outBoxX = fact.outBoxX;
  const outBoxY = fact.outBoxY;
  const outBoxW = fact.outBoxW;
  const outBoxH = fact.outBoxH;

  ctx.fillStyle = "#10b981";
  ctx.fillRect(outBoxX, outBoxY, outBoxW, outBoxH);
  ctx.strokeStyle = "#0f172a";
  ctx.lineWidth = 1.5;
  ctx.strokeRect(outBoxX, outBoxY, outBoxW, outBoxH);
  ctx.fillStyle = "#34d399";
  ctx.fillRect(outBoxX + 1, outBoxY + 1, outBoxW - 2, 4);

  // Dispenser Tray
  const trayX = fact.trayX;
  const trayY = fact.trayY;
  const trayW = fact.trayW;
  const trayH = fact.trayH;
  ctx.fillStyle = "#090d16";
  ctx.fillRect(trayX, trayY, trayW, trayH);

  if (outBoxHasDocs) {
    drawWordDocPacket(ctx, trayX + 2, trayY + 1);
    drawTextReportPacket(ctx, trayX + 10, trayY + 1);
  }

  // Clean Exterior "o/p box" Label
  drawCleanBadge(ctx, outBoxX + outBoxW / 2, outBoxY - 9, "o/p box", {
    bg: "rgba(15, 23, 42, 0.88)",
    border: "rgba(52, 211, 153, 0.5)",
    color: "#34d399",
    dotColor: "#10b981",
    fontSize: 8.5,
  });

  // Factory Windows
  const isNightLit = atm.night > 0.15 || atm.dusk > 0.35;
  const winColor = isNightLit ? "#f59e0b" : "#38bdf8";

  function drawWindow(wx: number, wy: number) {
    ctx.fillStyle = winColor;
    ctx.fillRect(wx, wy, 44, 28);
    ctx.strokeStyle = "#0f172a";
    ctx.lineWidth = 1.5;
    ctx.strokeRect(wx, wy, 44, 28);
  }
  drawWindow(fx + 24, fy + 24);
  drawWindow(fx + fw - 68, fy + 24);

  // Architectural Signboard: "CVents Factory" (Above Shutter Gate)
  const signW = Math.max(140, Math.round(fw * 0.32));
  const signH = 20;
  const signX = fx + Math.round((fw - signW) / 2);
  const signY = gateY - signH - 8;

  ctx.fillStyle = "#151e2e";
  ctx.beginPath();
  if (typeof ctx.roundRect === "function") {
    ctx.roundRect(signX, signY, signW, signH, 4);
  } else {
    ctx.rect(signX, signY, signW, signH);
  }
  ctx.fill();
  ctx.strokeStyle = "rgba(51, 65, 85, 0.75)";
  ctx.lineWidth = 1.5;
  ctx.stroke();

  // Corner rivets
  ctx.fillStyle = "#475569";
  ctx.fillRect(signX + 3.5, signY + 3.5, 2.5, 2.5);
  ctx.fillRect(signX + signW - 6, signY + 3.5, 2.5, 2.5);
  ctx.fillRect(signX + 3.5, signY + signH - 6, 2.5, 2.5);
  ctx.fillRect(signX + signW - 6, signY + signH - 6, 2.5, 2.5);

  ctx.save();
  ctx.font = "bold 11px system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillStyle = "#94a3b8";
  ctx.fillText("CVents Factory", signX + signW / 2, signY + signH / 2 + 0.5);
  ctx.restore();

  // Rooftop Chimneys & Steam
  const chimX1 = fx + Math.round(fw * 0.72);
  const chimX2 = chimX1 + 24;
  const chimY = fy - 26;
  ctx.fillStyle = "#78350f";
  ctx.fillRect(chimX1, chimY, 14, 26);
  ctx.fillRect(chimX2, chimY, 14, 26);

  // Billowing Steam Puffs
  for (let p = 0; p < 3; p++) {
    const pPhase = (time * 0.0015 + p * 0.33) % 1.0;
    const pY = chimY - pPhase * 36;
    const pAlpha = 0.5 * (1.0 - pPhase);
    ctx.fillStyle = `rgba(241, 245, 249, ${pAlpha})`;
    ctx.beginPath();
    ctx.arc(chimX1 + 7 + Math.sin(time * 0.003 + p) * 4, pY, 4 + pPhase * 8, 0, Math.PI * 2);
    ctx.arc(chimX2 + 7 + Math.sin(time * 0.003 + p + 1) * 4, pY, 4 + pPhase * 8, 0, Math.PI * 2);
    ctx.fill();
  }

  ctx.restore();
}

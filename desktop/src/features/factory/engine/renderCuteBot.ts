import { CuteBotConfig } from "./types";

export interface BotState {
  curY: number;
}

export function renderCuteBot(
  ctx: CanvasRenderingContext2D,
  bx: number,
  by: number,
  botTime: number,
  cfg: CuteBotConfig
): BotState {
  ctx.save();
  const bob = Math.sin(botTime * 0.005 + cfg.seed) * 2.5;
  const curY = by + bob;

  // 1. Soft Shadow Underneath Bot
  ctx.fillStyle = "rgba(15, 23, 42, 0.35)";
  ctx.beginPath();
  ctx.ellipse(bx, by + 16, 15, 4, 0, 0, Math.PI * 2);
  ctx.fill();

  // 2. Spherical Floating Chassis / Body
  ctx.fillStyle = cfg.bodyColor;
  ctx.beginPath();
  ctx.arc(bx, curY, 14, 0, Math.PI * 2);
  ctx.fill();

  // Bottom Shadow Arc on Body
  ctx.fillStyle = cfg.bodyDark;
  ctx.beginPath();
  ctx.arc(bx, curY + 2, 13.5, 0.15 * Math.PI, 0.85 * Math.PI);
  ctx.fill();

  // Top Light Highlight on Body
  ctx.fillStyle = "rgba(255, 255, 255, 0.4)";
  ctx.beginPath();
  ctx.arc(bx - 4, curY - 5, 4, 0, Math.PI * 2);
  ctx.fill();

  // 3. Round Belly Screen / Visor
  ctx.fillStyle = cfg.bellyColor;
  ctx.beginPath();
  ctx.ellipse(bx, curY + 2, 10, 8, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = cfg.bodyDark;
  ctx.lineWidth = 1;
  ctx.stroke();

  // 4. Expressive Blinking Eyes
  const isBlink = Math.sin(botTime * 0.002 + cfg.seed * 3) > 0.94;
  ctx.fillStyle = cfg.eyeColor;

  if (isBlink) {
    // Closed happy curve eyes ^ ^
    ctx.strokeStyle = cfg.eyeColor;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.arc(bx - 4, curY + 1, 2.5, Math.PI, 0);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(bx + 4, curY + 1, 2.5, Math.PI, 0);
    ctx.stroke();
  } else {
    // Big round cute eyes with spark catchlights
    ctx.beginPath();
    ctx.arc(bx - 4, curY + 1, 2.5, 0, Math.PI * 2);
    ctx.arc(bx + 4, curY + 1, 2.5, 0, Math.PI * 2);
    ctx.fill();

    // Catchlight white dots
    ctx.fillStyle = "#ffffff";
    ctx.beginPath();
    ctx.arc(bx - 4.8, curY + 0.2, 0.9, 0, Math.PI * 2);
    ctx.arc(bx + 3.2, curY + 0.2, 0.9, 0, Math.PI * 2);
    ctx.fill();
  }

  // Rosy Cheek Blushes
  ctx.fillStyle = "rgba(244, 114, 182, 0.45)";
  ctx.beginPath();
  ctx.arc(bx - 7, curY + 4, 2, 0, Math.PI * 2);
  ctx.arc(bx + 7, curY + 4, 2, 0, Math.PI * 2);
  ctx.fill();

  // 5. Cute Overhead Antenna with Glowing Status Cap
  ctx.strokeStyle = cfg.bodyDark;
  ctx.lineWidth = 1.8;
  ctx.beginPath();
  ctx.moveTo(bx, curY - 14);
  ctx.lineTo(bx, curY - 19);
  ctx.stroke();

  // Glowing antenna light bulb
  const antPulse = (Math.sin(botTime * 0.008 + cfg.seed) + 1) * 0.5;
  ctx.fillStyle = cfg.accentColor;
  ctx.beginPath();
  ctx.arc(bx, curY - 20, 2.8, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "rgba(255, 255, 255, " + (0.4 + antPulse * 0.6) + ")";
  ctx.beginPath();
  ctx.arc(bx, curY - 20, 1.2, 0, Math.PI * 2);
  ctx.fill();

  // 6. Tiny Floating Hands / Hover Thrusters
  const handSway = Math.sin(botTime * 0.007 + cfg.seed) * 1.5;
  ctx.fillStyle = cfg.accentColor;
  ctx.beginPath();
  ctx.arc(bx - 12, curY + 3 + handSway, 2.2, 0, Math.PI * 2);
  ctx.arc(bx + 12, curY + 3 - handSway, 2.2, 0, Math.PI * 2);
  ctx.fill();

  ctx.restore();
  return { curY };
}

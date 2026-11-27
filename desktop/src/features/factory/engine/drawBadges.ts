import { BadgeOptions } from "./types";

export function drawCleanBadge(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  text: string,
  options: BadgeOptions = {}
): void {
  const padX = options.padX ?? 6;
  const padY = options.padY ?? 3;
  const fontSize = options.fontSize ?? 9;
  const font = options.font ?? `bold ${fontSize}px 'SF Mono', 'Segoe UI Mono', 'Courier New', monospace`;

  ctx.save();
  ctx.font = font;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";

  const textW = ctx.measureText(text).width;
  const hasDot = options.dotColor !== undefined;
  const dotRadius = options.dotRadius ?? 2;
  const dotSpacing = hasDot ? dotRadius * 2 + 5 : 0;
  const badgeW = textW + padX * 2 + dotSpacing;
  const badgeH = fontSize + padY * 2 + 2;
  const bx = x - badgeW / 2;
  const by = y - badgeH / 2;

  // Background pill / plaque
  ctx.fillStyle = options.bg ?? "rgba(15, 23, 42, 0.88)";
  ctx.beginPath();
  if (typeof ctx.roundRect === "function") {
    ctx.roundRect(bx, by, badgeW, badgeH, options.radius ?? 4);
  } else {
    ctx.rect(bx, by, badgeW, badgeH);
  }
  ctx.fill();

  // Border
  if (options.border) {
    ctx.strokeStyle = options.border;
    ctx.lineWidth = options.borderWidth ?? 1;
    ctx.stroke();
  }

  // Micro Status Dot
  if (hasDot && options.dotColor) {
    const dotX = bx + padX + dotRadius;
    const dotY = y;
    ctx.fillStyle = options.dotColor;
    ctx.beginPath();
    ctx.arc(dotX, dotY, dotRadius, 0, Math.PI * 2);
    ctx.fill();
  }

  // Clean Text
  const textX = hasDot ? bx + padX + dotSpacing + textW / 2 : x;
  ctx.fillStyle = options.color ?? "#e2e8f0";
  ctx.fillText(text, textX, y + 0.5);

  ctx.restore();
}

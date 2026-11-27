export function draw7SegmentDigit(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  char: string,
  color: string,
  scale = 1.0,
  glow = false
): void {
  const segW = Math.round(10 * scale);
  const segH = Math.round(2 * scale);
  const segThick = Math.round(2 * scale);
  const hSegH = Math.round(8 * scale);

  const segs: Record<string, number[]> = {
    "0": [1, 1, 1, 1, 1, 1, 0],
    "1": [0, 1, 1, 0, 0, 0, 0],
    "2": [1, 1, 0, 1, 1, 0, 1],
    "3": [1, 1, 1, 1, 0, 0, 1],
    "4": [0, 1, 1, 0, 0, 1, 1],
    "5": [1, 0, 1, 1, 0, 1, 1],
    "6": [1, 0, 1, 1, 1, 1, 1],
    "7": [1, 1, 1, 0, 0, 0, 0],
    "8": [1, 1, 1, 1, 1, 1, 1],
    "9": [1, 1, 1, 1, 0, 1, 1],
    "-": [0, 0, 0, 0, 0, 0, 1],
    " ": [0, 0, 0, 0, 0, 0, 0],
  };

  const pattern = segs[char] ?? segs["-"];

  ctx.save();
  ctx.fillStyle = color;
  if (glow) {
    ctx.shadowColor = color;
    ctx.shadowBlur = 4 * scale;
  }

  // Segment a: Top horizontal
  if (pattern[0]) ctx.fillRect(x + segThick, y, segW - segThick * 2, segH);
  // Segment b: Top-right vertical
  if (pattern[1]) ctx.fillRect(x + segW - segThick, y + segH, segThick, hSegH - segH);
  // Segment c: Bottom-right vertical
  if (pattern[2]) ctx.fillRect(x + segW - segThick, y + hSegH + segH, segThick, hSegH - segH);
  // Segment d: Bottom horizontal
  if (pattern[3]) ctx.fillRect(x + segThick, y + hSegH * 2, segW - segThick * 2, segH);
  // Segment e: Bottom-left vertical
  if (pattern[4]) ctx.fillRect(x, y + hSegH + segH, segThick, hSegH - segH);
  // Segment f: Top-left vertical
  if (pattern[5]) ctx.fillRect(x, y + segH, segThick, hSegH - segH);
  // Segment g: Middle horizontal
  if (pattern[6]) ctx.fillRect(x + segThick, y + hSegH, segW - segThick * 2, segH);

  ctx.restore();
}

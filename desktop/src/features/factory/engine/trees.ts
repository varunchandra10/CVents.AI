export function drawLeafyOakTree(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  h: number,
  sway: number
): void {
  ctx.save();
  // Tree Trunk (Tapered woody cylinder)
  const trunkW = Math.max(10, Math.round(h * 0.16));
  const trunkH = Math.round(h * 0.44);

  // Deep Root Base Flairs
  ctx.fillStyle = "#331800";
  ctx.beginPath();
  ctx.moveTo(x - trunkW * 0.9, y);
  ctx.quadraticCurveTo(x - trunkW * 0.4, y - trunkH * 0.3, x - trunkW * 0.5, y - trunkH);
  ctx.lineTo(x + trunkW * 0.5, y - trunkH);
  ctx.quadraticCurveTo(x + trunkW * 0.4, y - trunkH * 0.3, x + trunkW * 0.9, y);
  ctx.closePath();
  ctx.fill();

  // Bark Shading
  ctx.fillStyle = "#452205";
  ctx.fillRect(x - trunkW * 0.4, y - trunkH, trunkW * 0.8, trunkH);
  ctx.fillStyle = "#5c330a";
  ctx.fillRect(x - trunkW * 0.2, y - trunkH, trunkW * 0.4, trunkH);

  // Main Boughs branching upward
  ctx.strokeStyle = "#331800";
  ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.moveTo(x, y - trunkH);
  ctx.quadraticCurveTo(x - 12 + sway * 3, y - trunkH - 18, x - 20 + sway * 5, y - trunkH - 30);
  ctx.moveTo(x, y - trunkH);
  ctx.quadraticCurveTo(x + 10 + sway * 3, y - trunkH - 18, x + 18 + sway * 5, y - trunkH - 28);
  ctx.stroke();

  // Multi-tiered Lush Oak Foliage Clusters
  const crownRadius = h * 0.38;
  const crownCenterY = y - trunkH - crownRadius * 0.7;

  // Layer 1: Dark Forest Silhouette Base
  ctx.fillStyle = "#14532d";
  ctx.beginPath();
  ctx.arc(x - crownRadius * 0.45 + sway * 3, crownCenterY + 4, crownRadius * 0.65, 0, Math.PI * 2);
  ctx.arc(x + crownRadius * 0.45 + sway * 3, crownCenterY + 4, crownRadius * 0.65, 0, Math.PI * 2);
  ctx.arc(x + sway * 4, crownCenterY - crownRadius * 0.2, crownRadius * 0.85, 0, Math.PI * 2);
  ctx.fill();

  // Layer 2: Vibrant Mid-Tone Emerald
  ctx.fillStyle = "#15803d";
  ctx.beginPath();
  ctx.arc(x - crownRadius * 0.35 + sway * 3.5, crownCenterY - 2, crownRadius * 0.55, 0, Math.PI * 2);
  ctx.arc(x + crownRadius * 0.35 + sway * 3.5, crownCenterY - 2, crownRadius * 0.55, 0, Math.PI * 2);
  ctx.arc(x + sway * 4.5, crownCenterY - crownRadius * 0.35, crownRadius * 0.7, 0, Math.PI * 2);
  ctx.fill();

  // Layer 3: Sunlit Leaf Highlights
  ctx.fillStyle = "#22c55e";
  ctx.beginPath();
  ctx.arc(x - crownRadius * 0.25 + sway * 4, crownCenterY - crownRadius * 0.25, crownRadius * 0.4, 0, Math.PI * 2);
  ctx.arc(x + crownRadius * 0.2 + sway * 4, crownCenterY - crownRadius * 0.35, crownRadius * 0.42, 0, Math.PI * 2);
  ctx.arc(x + sway * 5, crownCenterY - crownRadius * 0.5, crownRadius * 0.48, 0, Math.PI * 2);
  ctx.fill();

  ctx.restore();
}

export function drawEvergreenPineTree(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  h: number,
  sway: number
): void {
  ctx.save();
  const trunkW = Math.max(8, Math.round(h * 0.1));
  const trunkH = Math.round(h * 0.22);

  // Pine Trunk
  ctx.fillStyle = "#2d1500";
  ctx.fillRect(x - trunkW / 2, y - trunkH, trunkW, trunkH);
  ctx.fillStyle = "#3d1f05";
  ctx.fillRect(x - trunkW / 4, y - trunkH, trunkW / 2, trunkH);

  // 4 Stepped Triangular Pine Needle Tiers
  const numTiers = 4;
  const tierH = (h - trunkH) / numTiers;

  for (let i = 0; i < numTiers; i++) {
    const tierBottomY = y - trunkH - i * (tierH * 0.72);
    const tierTopY = tierBottomY - tierH * 1.35;
    const tierW = (h * 0.48) * (1.0 - i * 0.18);
    const tSway = sway * (1.2 + i * 0.8);

    // Deep Pine Green Shadow
    ctx.fillStyle = "#064e3b";
    ctx.beginPath();
    ctx.moveTo(x - tierW / 2, tierBottomY);
    ctx.lineTo(x + tSway, tierTopY);
    ctx.lineTo(x + tierW / 2, tierBottomY);
    ctx.closePath();
    ctx.fill();

    // Vibrant Alpine Pine Green
    ctx.fillStyle = "#047857";
    ctx.beginPath();
    ctx.moveTo(x - tierW * 0.42, tierBottomY);
    ctx.lineTo(x + tSway, tierTopY + 2);
    ctx.lineTo(x + tierW * 0.42, tierBottomY);
    ctx.closePath();
    ctx.fill();

    // Crest Highlight Tip
    ctx.fillStyle = "#10b981";
    ctx.beginPath();
    ctx.moveTo(x - tierW * 0.22, tierBottomY);
    ctx.lineTo(x + tSway, tierTopY + 4);
    ctx.lineTo(x + tierW * 0.05, tierBottomY);
    ctx.closePath();
    ctx.fill();
  }

  ctx.restore();
}

export function drawFloweringBlossomTree(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  h: number,
  sway: number
): void {
  ctx.save();
  const trunkW = Math.max(9, Math.round(h * 0.14));
  const trunkH = Math.round(h * 0.4);

  // Weathered Fruitwood Trunk
  ctx.fillStyle = "#3b1e08";
  ctx.fillRect(x - trunkW / 2, y - trunkH, trunkW, trunkH);

  // Canopy
  const crownRadius = h * 0.36;
  const crownCenterY = y - trunkH - crownRadius * 0.65;

  ctx.fillStyle = "#166534";
  ctx.beginPath();
  ctx.arc(x - crownRadius * 0.4 + sway * 2.5, crownCenterY, crownRadius * 0.6, 0, Math.PI * 2);
  ctx.arc(x + crownRadius * 0.4 + sway * 2.5, crownCenterY, crownRadius * 0.6, 0, Math.PI * 2);
  ctx.arc(x + sway * 3.5, crownCenterY - crownRadius * 0.25, crownRadius * 0.72, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = "#22c55e";
  ctx.beginPath();
  ctx.arc(x - crownRadius * 0.25 + sway * 3, crownCenterY - 4, crownRadius * 0.45, 0, Math.PI * 2);
  ctx.arc(x + crownRadius * 0.25 + sway * 3, crownCenterY - 4, crownRadius * 0.45, 0, Math.PI * 2);
  ctx.arc(x + sway * 4, crownCenterY - crownRadius * 0.35, crownRadius * 0.55, 0, Math.PI * 2);
  ctx.fill();

  // White and Pink Meadow Flower Petals
  const petalOffsets = [
    [-18, -12, "#fbcfe8"],
    [14, -16, "#f472b6"],
    [-6, -26, "#ffffff"],
    [20, 4, "#fbcfe8"],
    [-24, 2, "#f472b6"],
    [6, -10, "#ffffff"],
    [-12, -20, "#fbcfe8"],
    [12, -24, "#ffffff"],
  ] as const;

  for (const [ox, oy, pCol] of petalOffsets) {
    ctx.fillStyle = pCol;
    ctx.beginPath();
    ctx.arc(x + ox + sway * 3, crownCenterY + oy, 2.8, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#fbbf24";
    ctx.beginPath();
    ctx.arc(x + ox + sway * 3, crownCenterY + oy, 1.0, 0, Math.PI * 2);
    ctx.fill();
  }

  ctx.restore();
}

export function drawScenicTrees(
  ctx: CanvasRenderingContext2D,
  time: number,
  groundY: number,
  factRight: number,
  canvasWidth: number
): void {
  const sway1 = Math.sin(time * 0.0018) * 2.2;
  const sway2 = Math.sin(time * 0.0022 + 1.2) * 2.5;
  const sway3 = Math.sin(time * 0.0016 + 2.5) * 2.0;

  // Tree 1: Stately Old-Growth Oak in Far-Left Meadow
  drawLeafyOakTree(ctx, 42, groundY, 112, sway1);

  // Right-side Meadow Trees
  const rightSpace = canvasWidth - factRight;
  if (rightSpace > 120) {
    // Tree 2: Majestic Evergreen Alpine Pine in Mid-Right Meadow
    const tree2X = Math.round(factRight + rightSpace * 0.38);
    drawEvergreenPineTree(ctx, tree2X, groundY, 118, sway2);

    // Tree 3: Picturesque Flowering Orchard Tree on Far-Right Meadow
    if (rightSpace > 200) {
      const tree3X = Math.round(factRight + rightSpace * 0.78);
      drawFloweringBlossomTree(ctx, tree3X, groundY, 96, sway3);
    }
  }
}

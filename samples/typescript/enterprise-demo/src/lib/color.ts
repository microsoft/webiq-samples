// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

export function hexToRgb(hex: string): [number, number, number] {
  let h = hex.trim().replace('#', '');
  if (h.length === 3) h = h.split('').map((c) => c + c).join('');
  if (!/^[0-9a-fA-F]{6}$/.test(h)) return [128, 128, 128];
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}

export function rgbToHex([r, g, b]: [number, number, number]): string {
  const c = (x: number) => Math.round(Math.max(0, Math.min(255, x))).toString(16).padStart(2, '0');
  return `#${c(r)}${c(g)}${c(b)}`;
}

export function luminance(hex: string): number {
  const [r, g, b] = hexToRgb(hex).map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/**
 * Dark means white text has better contrast than black text. The crossover is at luminance ≈ 0.179;
 * a higher threshold would make white text unreadable on mid-tone backgrounds such as orange, cyan, or brand green.
 */
export const isDark = (hex: string): boolean => contrastRatio(hex, '#FFFFFF') > contrastRatio(hex, '#000000');

export function mix(a: string, b: string, t: number): string {
  const A = hexToRgb(a);
  const B = hexToRgb(b);
  return rgbToHex([A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t, A[2] + (B[2] - A[2]) * t]);
}

export function alpha(hex: string, a: number): string {
  const [r, g, b] = hexToRgb(hex);
  return `rgba(${r}, ${g}, ${b}, ${a})`;
}

export function contrastRatio(a: string, b: string): number {
  const la = luminance(a);
  const lb = luminance(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

/** Text on a color: white when it meets 4.5:1 contrast; otherwise near-black, darkened as needed. */
export const contrastText = (bg: string): string => (contrastRatio(bg, '#FFFFFF') >= 4.5 ? '#FFFFFF' : ensureContrast('#111827', bg));

/**
 * Lighten or darken fg until it reaches the minimum contrast on bg. It can reach pure white or black,
 * so a minimum of 4.5 or lower is always attainable (the worst background reaches 4.58:1 at the right extreme).
 */
export function ensureContrast(fg: string, bg: string, min = 4.5): string {
  return ensureContrastOn(fg, [bg], isDark(bg) ? '#FFFFFF' : '#000000', min);
}

/**
 * Like ensureContrast, but across several backgrounds (base, raised, hover...) in a fixed direction.
 * If neither extreme meets the minimum on every background, return the extreme.
 */
export function ensureContrastOn(fg: string, bgs: string[], toward: string, min = 4.5): string {
  const worst = (c: string) => Math.min(...bgs.map((b) => contrastRatio(c, b)));
  let out = fg;
  for (let i = 1; i <= 15 && worst(out) < min; i++) out = mix(fg, toward, Math.min(1, i * 0.07));
  return out;
}

/**
 * Text and border palette that remains legible on a given background. Text is adjusted to 4.5:1 against
 * the background, its raised variant, and hover state so user-selected colors remain accessible
 * (included themes only darken muted text slightly).
 */
export function surfaceTokens(bg: string) {
  const dark = isDark(bg);
  const toward = dark ? '#FFFFFF' : '#000000';
  const layers = (tint: string) => {
    const [ra, ha] = dark ? [0.05, 0.06] : [0.025, 0.045];
    return { raised: mix(bg, tint, ra), hovered: mix(bg, tint, ha), hover: alpha(tint, ha) };
  };
  // Raised and hover colors move away from the background toward the text color. On mid-tones this can
  // prevent 4.5:1 contrast even with pure white or black, so move them in the opposite direction instead.
  let L = layers(dark ? '#FFFFFF' : '#0F172A');
  if (Math.min(contrastRatio(toward, L.raised), contrastRatio(toward, L.hovered)) < 4.5) L = layers(dark ? '#000000' : '#FFFFFF');
  const fit = (fg: string) => ensureContrastOn(fg, [bg, L.raised, L.hovered], toward);
  return {
    text: fit(dark ? '#E8EBF2' : '#172033'),
    muted: fit(dark ? '#A3ACBE' : '#566074'),
    faint: fit(dark ? '#8C95A8' : '#6B7486'),
    border: dark ? 'rgba(255,255,255,0.10)' : 'rgba(15,23,42,0.10)',
    borderStrong: dark ? 'rgba(255,255,255,0.18)' : 'rgba(15,23,42,0.18)',
    /** Semitransparent hover layer and the resulting color on the background. */
    hover: L.hover,
    hovered: L.hovered,
    raised: L.raised,
    dark,
  };
}

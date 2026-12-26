import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(import.meta.dirname, "../../app/globals.css"), "utf8");

const tokens = new Map(
  [...css.matchAll(/--([\w-]+):\s*light-dark\((#[0-9a-f]{6}),\s*(#[0-9a-f]{6})\)/g)].map(
    ([, name, light, dark]) => [name, { light, dark }] as const
  )
);

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5]
    .map((start) => parseInt(hex.slice(start, start + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

function color(name: string, theme: "light" | "dark"): string {
  if (name === "white") return "#ffffff";
  const token = tokens.get(name);
  if (!token) throw new Error(`No light-dark() token named --${name} in globals.css`);
  return token[theme];
}

const SURFACES = ["canvas", "canvas-strong", "surface", "surface-muted"];
const PAIRS: [text: string, backgrounds: string[]][] = [
  ["ink", [...SURFACES, "accent-soft", "mark"]],
  ["ink-muted", SURFACES],
  ["ink-subtle", SURFACES],
  ["accent", [...SURFACES, "accent-soft"]],
  ["accent-strong", [...SURFACES, "accent-soft"]],
  ["white", ["accent-solid", "accent-solid-hover"]],
  ["warning-ink", ["warning", "surface"]],
  ["danger-ink", ["danger", "surface", "canvas"]],
  ["info-ink", ["info"]],
  ["success-ink", ["success"]],
];

describe.each(["light", "dark"] as const)("%s palette", (theme) => {
  it.each(PAIRS.flatMap(([text, backgrounds]) => backgrounds.map((bg) => [text, bg])))(
    "%s on %s is at least 4.5:1",
    (text, bg) => {
      expect(contrast(color(text, theme), color(bg, theme))).toBeGreaterThanOrEqual(4.5);
    }
  );
});

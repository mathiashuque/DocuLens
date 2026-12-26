"use client";

import { useServerInsertedHTML } from "next/navigation";

import { THEME_INIT_SCRIPT } from "@/lib/theme";

/**
 * Applies a stored theme before the first paint, so a visitor whose choice
 * differs from their system never sees a flash of the other theme. The choice
 * lives in localStorage rather than a cookie because reading a cookie in the
 * root layout would turn the static pages dynamic. Inserted into the server
 * HTML only: React would warn about, and not run, a script rendered on the client.
 */
export function ThemeScript() {
  useServerInsertedHTML(() => (
    <script id="theme-init" dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
  ));
  return null;
}

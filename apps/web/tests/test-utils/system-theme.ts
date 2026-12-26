/**
 * Overrides `window.matchMedia` so `(prefers-color-scheme: dark)` reports the
 * given theme, optionally alongside a reduced-motion preference. Returns a
 * function that restores the previous mock.
 */
export function mockSystemTheme(theme: "light" | "dark", { reducedMotion = false } = {}) {
  const original = window.matchMedia;
  window.matchMedia = (query: string) =>
    ({
      matches: query.includes("prefers-color-scheme: dark")
        ? theme === "dark"
        : query.includes("prefers-reduced-motion") && reducedMotion,
      media: query,
      onchange: null,
      addListener: () => {},
      removeListener: () => {},
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
    }) as MediaQueryList;

  return () => {
    window.matchMedia = original;
  };
}

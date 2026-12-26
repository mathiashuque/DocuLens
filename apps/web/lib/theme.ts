export const THEME_STORAGE_KEY = "doculens-theme";

export type Theme = "light" | "dark";

function isTheme(value: unknown): value is Theme {
  return value === "light" || value === "dark";
}

function systemTheme(): Theme {
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

// Storage access throws when the visitor blocks site data. The theme must
// still switch for the current page, so every access here fails quietly.
function readStoredTheme(): Theme | null {
  try {
    const stored = localStorage.getItem(THEME_STORAGE_KEY);
    return isTheme(stored) ? stored : null;
  } catch {
    return null;
  }
}

function storeTheme(theme: Theme | null) {
  try {
    if (theme) localStorage.setItem(THEME_STORAGE_KEY, theme);
    else localStorage.removeItem(THEME_STORAGE_KEY);
  } catch {
    // The choice just won't outlive this page.
  }
}

/** The theme on screen now: the visitor's choice, or else the system's. */
export function currentTheme(): Theme {
  const chosen = document.documentElement.dataset.theme;
  return isTheme(chosen) ? chosen : systemTheme();
}

export function applyStoredTheme() {
  const stored = readStoredTheme();
  if (stored) document.documentElement.dataset.theme = stored;
}

/**
 * Flips the theme. Landing back on the system's own theme clears the choice
 * instead of storing it, so the site resumes following the system.
 */
export function toggleTheme(): Theme {
  const next: Theme = currentTheme() === "dark" ? "light" : "dark";
  if (next === systemTheme()) {
    delete document.documentElement.dataset.theme;
    storeTheme(null);
  } else {
    document.documentElement.dataset.theme = next;
    storeTheme(next);
  }
  return next;
}

/** `applyStoredTheme` as an inline script, to run before the first paint. */
export const THEME_INIT_SCRIPT = `try{var t=localStorage.getItem("${THEME_STORAGE_KEY}");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}`;

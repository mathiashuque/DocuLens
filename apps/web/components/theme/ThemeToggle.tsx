"use client";

import { useLayoutEffect, type MouseEvent } from "react";

import { applyStoredTheme, toggleTheme } from "@/lib/theme";

/**
 * The visible icon is chosen by CSS (`dark:`), not React state: the server
 * can't know the theme, so this keeps server and client markup identical.
 */
export function ThemeToggle({ label }: { label: string }) {
  // Switching language is a client-side navigation that recreates <html>,
  // which drops the attribute the inline script set on first load.
  useLayoutEffect(applyStoredTheme, []);

  function handleClick(event: MouseEvent<HTMLButtonElement>) {
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduceMotion || !document.startViewTransition) {
      toggleTheme();
      return;
    }

    const { left, top, width, height } = event.currentTarget.getBoundingClientRect();
    const x = left + width / 2;
    const y = top + height / 2;
    const radius = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));
    const { style } = document.documentElement;
    style.setProperty("--theme-x", `${x}px`);
    style.setProperty("--theme-y", `${y}px`);
    style.setProperty("--theme-radius", `${radius}px`);
    document.startViewTransition(() => {
      toggleTheme();
    });
  }

  return (
    <button
      type="button"
      onClick={handleClick}
      aria-label={label}
      title={label}
      className="flex h-8 w-8 items-center justify-center rounded-md text-ink-muted transition-colors hover:bg-canvas-strong hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
    >
      <svg
        viewBox="0 0 16 16"
        width="16"
        height="16"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.4"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        <path className="dark:hidden" d="M13.5 9.6A5.8 5.8 0 0 1 6.4 2.5a5.8 5.8 0 1 0 7.1 7.1Z" />
        <g className="hidden dark:inline">
          <circle cx="8" cy="8" r="2.8" />
          <path d="M8 1.5v1.2M8 13.3v1.2M1.5 8h1.2M13.3 8h1.2M3.4 3.4l.85.85M11.75 11.75l.85.85M12.6 3.4l-.85.85M4.25 11.75l-.85.85" />
        </g>
      </svg>
    </button>
  );
}

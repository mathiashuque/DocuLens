import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ThemeToggle } from "@/components/theme/ThemeToggle";
import { THEME_STORAGE_KEY } from "@/lib/theme";
import { mockSystemTheme } from "../../test-utils/system-theme";

const root = document.documentElement;
let restore = () => {};

function stubViewTransition() {
  const start = vi.fn((update: () => void) => update());
  Object.defineProperty(document, "startViewTransition", { value: start, configurable: true });
  return start;
}

beforeEach(() => {
  localStorage.clear();
  delete root.dataset.theme;
  restore = mockSystemTheme("light");
});

afterEach(() => {
  restore();
  Reflect.deleteProperty(document, "startViewTransition");
});

describe("ThemeToggle", () => {
  it("switches theme and remembers it without View Transitions support", async () => {
    render(<ThemeToggle label="Switch color theme" />);
    await userEvent.click(screen.getByRole("button", { name: "Switch color theme" }));
    expect(root.dataset.theme).toBe("dark");
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
  });

  it("reapplies the stored theme on mount, since a language switch can recreate <html>", () => {
    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    render(<ThemeToggle label="Switch color theme" />);
    expect(root.dataset.theme).toBe("dark");
  });

  it("uses a view transition where supported", async () => {
    const start = stubViewTransition();
    render(<ThemeToggle label="Switch color theme" />);
    await userEvent.click(screen.getByRole("button"));
    expect(start).toHaveBeenCalledTimes(1);
    expect(root.dataset.theme).toBe("dark");
  });

  it("switches instantly under reduced motion", async () => {
    restore();
    restore = mockSystemTheme("light", { reducedMotion: true });
    const start = stubViewTransition();
    render(<ThemeToggle label="Switch color theme" />);
    await userEvent.click(screen.getByRole("button"));
    expect(start).not.toHaveBeenCalled();
    expect(root.dataset.theme).toBe("dark");
  });
});

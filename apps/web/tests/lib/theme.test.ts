import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  applyStoredTheme,
  currentTheme,
  THEME_INIT_SCRIPT,
  THEME_STORAGE_KEY,
  toggleTheme,
} from "@/lib/theme";
import { mockSystemTheme } from "../test-utils/system-theme";

const root = document.documentElement;
let restore = () => {};

beforeEach(() => {
  localStorage.clear();
  delete root.dataset.theme;
  restore = mockSystemTheme("light");
});

afterEach(() => {
  restore();
  vi.restoreAllMocks();
});

describe("toggleTheme", () => {
  it("overrides the system theme and stores the choice", () => {
    expect(toggleTheme()).toBe("dark");
    expect(root.dataset.theme).toBe("dark");
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
  });

  it("goes back to following the system when the choice matches it again", () => {
    toggleTheme();
    expect(toggleTheme()).toBe("light");
    expect(root.dataset.theme).toBeUndefined();
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBeNull();
  });

  it("starts from the system theme when nothing is stored", () => {
    restore();
    restore = mockSystemTheme("dark");
    expect(currentTheme()).toBe("dark");
    expect(toggleTheme()).toBe("light");
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
  });

  it("still switches the page when storage is blocked", () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("blocked", "SecurityError");
    });
    expect(toggleTheme()).toBe("dark");
    expect(root.dataset.theme).toBe("dark");
  });
});

describe("applyStoredTheme", () => {
  it("applies a stored choice", () => {
    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    applyStoredTheme();
    expect(root.dataset.theme).toBe("dark");
  });

  it("ignores unknown stored values", () => {
    localStorage.setItem(THEME_STORAGE_KEY, "sepia");
    applyStoredTheme();
    expect(root.dataset.theme).toBeUndefined();
  });

  it("does not throw when storage is blocked", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new DOMException("blocked", "SecurityError");
    });
    expect(() => applyStoredTheme()).not.toThrow();
  });
});

describe("THEME_INIT_SCRIPT", () => {
  const run = () => new Function(THEME_INIT_SCRIPT)();

  it("applies a stored choice and ignores anything else", () => {
    run();
    expect(root.dataset.theme).toBeUndefined();
    localStorage.setItem(THEME_STORAGE_KEY, "sepia");
    run();
    expect(root.dataset.theme).toBeUndefined();
    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    run();
    expect(root.dataset.theme).toBe("dark");
  });
});

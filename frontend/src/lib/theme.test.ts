import { describe, expect, it } from "vitest";
import { nextChoice, parseChoice, resolveTheme } from "./theme";

describe("theme", () => {
  it("test_theme_resolves_system_to_media_query_when_no_choice", () => {
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");
  });
  it("test_theme_choice_wins_over_media_query", () => {
    expect(resolveTheme("light", true)).toBe("light");
    expect(resolveTheme("dark", false)).toBe("dark");
  });
  it("test_theme_ignores_invalid_stored_value", () => {
    expect(parseChoice("purple")).toBe("system");
    expect(parseChoice(null)).toBe("system");
    expect(parseChoice("dark")).toBe("dark");
  });
  it("test_theme_cycle_order", () => {
    expect(nextChoice("system")).toBe("light");
    expect(nextChoice("light")).toBe("dark");
    expect(nextChoice("dark")).toBe("system");
  });
});

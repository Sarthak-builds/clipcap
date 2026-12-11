export type ThemeChoice = "system" | "light" | "dark";
export type ResolvedTheme = "light" | "dark";

export const THEME_KEY = "clipcap-theme";
const CHOICES: readonly ThemeChoice[] = ["system", "light", "dark"];

/** Parse a stored value. Anything unknown means "system" (storage may hold old or edited data). */
export function parseChoice(raw: string | null | undefined): ThemeChoice {
  return CHOICES.find((c) => c === raw) ?? "system";
}

export function resolveTheme(choice: ThemeChoice, prefersDark: boolean): ResolvedTheme {
  if (choice === "system") return prefersDark ? "dark" : "light";
  return choice;
}

export function nextChoice(choice: ThemeChoice): ThemeChoice {
  return CHOICES[(CHOICES.indexOf(choice) + 1) % CHOICES.length] ?? "system";
}

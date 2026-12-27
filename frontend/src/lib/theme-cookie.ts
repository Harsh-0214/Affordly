export type Theme = "light" | "dark";

export const THEME_COOKIE = "theme";
export const COLOUR_COOKIE = "accent";

export function parseTheme(value: string | undefined): Theme | undefined {
  return value === "light" || value === "dark" ? value : undefined;
}

/** Anyone can edit a cookie, and this one ends up in the page, so only a plain hex colour passes. */
export function parseColour(value: string | undefined): string | undefined {
  return value && /^#[0-9a-f]{6}$/.test(value) ? value : undefined;
}

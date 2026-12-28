export type Theme = "light" | "dark";

export const THEME_COOKIE = "theme";
/** The colour of whoever is signed in, kept here so that pages come in it from the first paint. */
export const COLOUR_COOKIE = "app-colour";
/** From before the colour belonged to the account. It is moved there once. */
export const OLD_COLOUR_COOKIE = "accent";
/** Which name it has depends on whether the site runs over https. */
export const SESSION_COOKIES = ["__Host-affordly", "affordly_session"];

export function parseTheme(value: string | undefined): Theme | undefined {
  return value === "light" || value === "dark" ? value : undefined;
}

/** Anyone can edit a cookie, and this one ends up in the page, so only a plain hex colour passes. */
export function parseColour(value: string | undefined): string | undefined {
  return value && /^#[0-9a-f]{6}$/.test(value) ? value : undefined;
}

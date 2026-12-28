import "@fontsource-variable/mona-sans/wdth.css";
import "./globals.css";
import type { Metadata, Viewport } from "next";
import { cookies } from "next/headers";
import { connection } from "next/server";
import type { CSSProperties, ReactNode } from "react";
import { paletteFor } from "@/lib/palette";
import {
  COLOUR_COOKIE,
  parseColour,
  parseTheme,
  SESSION_COOKIES,
  THEME_COOKIE,
} from "@/lib/theme-cookie";

export const metadata: Metadata = {
  title: { default: "Affordly: your money, month by month", template: "%s · Affordly" },
  // An iPhone reads these instead of the manifest.
  appleWebApp: { capable: true, title: "Affordly" },
  description:
    "A personal finance tracker for Canada. Bring in statements and portfolio screenshots, and see every account, every month, sorted for you.",
};

const PAGE = { light: "#f4f1e8", dark: "#0f0f0f" };

async function pickedTheme() {
  return parseTheme((await cookies()).get(THEME_COOKIE)?.value);
}

/** Sent with the page itself, so nothing is ever painted in the wrong colour first. */
async function pickedColours(): Promise<CSSProperties | undefined> {
  const jar = await cookies();
  // The colour belongs to an account, so without one the app comes in its own green.
  if (!SESSION_COOKIES.some((name) => jar.has(name))) return undefined;
  const picked = parseColour(jar.get(COLOUR_COOKIE)?.value);
  return picked ? (paletteFor(picked) as CSSProperties) : undefined;
}

export async function generateViewport(): Promise<Viewport> {
  const picked = await pickedTheme();
  return {
    themeColor: picked
      ? PAGE[picked]
      : [
          { media: "(prefers-color-scheme: light)", color: PAGE.light },
          { media: "(prefers-color-scheme: dark)", color: PAGE.dark },
        ],
  };
}

export default async function RootLayout({ children }: { children: ReactNode }) {
  // Each page carries a fresh security nonce, so pages are rendered per request.
  await connection();
  return (
    <html lang="en-CA" data-theme={await pickedTheme()} style={await pickedColours()}>
      <body>
        <a
          href="#main"
          className="sr-only z-50 rounded-sm bg-night text-white px-4 py-2 font-bold focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
        >
          Skip to content
        </a>
        {children}
      </body>
    </html>
  );
}

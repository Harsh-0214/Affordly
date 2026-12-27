import "@fontsource-variable/ibm-plex-sans/wght.css";
import "./globals.css";
import type { Metadata, Viewport } from "next";
import { cookies } from "next/headers";
import { connection } from "next/server";
import type { ReactNode } from "react";
import { parseTheme, THEME_COOKIE } from "@/lib/theme-cookie";

export const metadata: Metadata = {
  title: { default: "Affordly: your money, month by month", template: "%s · Affordly" },
  description:
    "A personal finance tracker for Canada. Bring in statements and portfolio screenshots, and see every account, every month, sorted for you.",
};

const PAGE = { light: "#f3f4f7", dark: "#0c0e14" };

async function pickedTheme() {
  return parseTheme((await cookies()).get(THEME_COOKIE)?.value);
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
    <html lang="en-CA" data-theme={await pickedTheme()}>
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

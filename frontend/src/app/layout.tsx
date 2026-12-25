import "@fontsource-variable/hanken-grotesk/wght.css";
import "./globals.css";
import type { Metadata, Viewport } from "next";
import { cookies } from "next/headers";
import { connection } from "next/server";
import type { ReactNode } from "react";
import { parseTheme, THEME_COOKIE } from "@/lib/theme-cookie";

export const metadata: Metadata = {
  title: { default: "Affordly: know what you can afford", template: "%s · Affordly" },
  description:
    "See where your money goes, plan a budget and find out what you can afford. Made for Canada.",
};

const PAGE = { light: "#f2f7f1", dark: "#08120d" };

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
          className="sr-only z-50 rounded-full bg-night text-white px-4 py-2 font-bold focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
        >
          Skip to content
        </a>
        {children}
      </body>
    </html>
  );
}

import "@fontsource/b612/latin-400.css";
import "@fontsource/b612/latin-700.css";
import "./globals.css";
import type { Metadata, Viewport } from "next";
import { connection } from "next/server";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: { default: "Runway: know what you can afford", template: "%s · Runway" },
  description:
    "See where your money goes, plan a budget and find out what you can afford. Made for Canada.",
};

export const viewport: Viewport = { themeColor: "#17262b" };

export default async function RootLayout({ children }: { children: ReactNode }) {
  // Each page carries a fresh security nonce, so pages are rendered per request.
  await connection();
  return (
    <html lang="en-CA">
      <body>
        <a
          href="#main"
          className="sr-only z-50 rounded-sm bg-sign px-4 py-2 font-bold focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
        >
          Skip to content
        </a>
        {children}
      </body>
    </html>
  );
}

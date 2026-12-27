import type { NextConfig } from "next";

const config: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  agentRules: false,
  // Ask Affordly stops itself after 45 seconds. The default here, 30, would cut it off first.
  experimental: { proxyTimeout: 60_000 },
  // The screenshot reader runs in its own worker, the only place that may compile WebAssembly.
  // It can reach our own site and nothing else.
  headers: async () => [
    {
      source: "/ocr/:file*",
      headers: [
        {
          key: "Content-Security-Policy",
          value: "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'",
        },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Cache-Control", value: "public, max-age=86400" },
      ],
    },
  ],
};

export default config;

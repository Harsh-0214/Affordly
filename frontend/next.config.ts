import type { NextConfig } from "next";

const config: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  agentRules: false,
  // Ask Affordly stops itself after 45 seconds. The default here, 30, would cut it off first.
  experimental: { proxyTimeout: 60_000 },
};

export default config;

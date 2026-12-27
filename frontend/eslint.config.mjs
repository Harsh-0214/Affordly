import nextVitals from "eslint-config-next/core-web-vitals";
import nextTypescript from "eslint-config-next/typescript";

const config = [
  ...nextVitals,
  ...nextTypescript,
  {
    ignores: [
      ".next/**",
      "src/lib/api-types.ts",
      "playwright-report/**",
      "test-results/**",
      "public/ocr/**",
    ],
  },
];

export default config;

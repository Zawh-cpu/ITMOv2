import { defineConfig } from "vitest/config";
import path from "node:path";

export default defineConfig({
  resolve: { alias: { "@": path.resolve(__dirname, "src") } },
  test: {
    environment: "jsdom", include: ["src/**/*.test.{ts,tsx}"],
    setupFiles: ['src/test/setup.ts'],
    environmentOptions: { jsdom: { url: 'http://localhost:3000' } },
    testTimeout: 10000,
  },
});

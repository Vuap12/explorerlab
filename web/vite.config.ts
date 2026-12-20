import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// The build goes to dist/, with assets under /static/ so the Python server
// (chainlab's hardened handler) can serve them without a second web server.
export default defineConfig({
  plugins: [react()],
  base: "/",
  build: {
    outDir: "dist",
    assetsDir: "static",
    sourcemap: false,
  },
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8090",
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    include: ["src/**/*.test.{ts,tsx}"],
  },
});

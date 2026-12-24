/** Vite is the program that serves this page while we work on it, and builds the finished one. */

import { defineConfig } from "vite";

/** The server in Python. `uv run xpired serve` starts it. */
const ENGINE = "http://127.0.0.1:8770";

const PORT = 8771;

export default defineConfig({
  preview: { port: PORT },
  server: {
    host: "127.0.0.1",
    port: PORT,
    strictPort: true,
    /*
     * The page asks its own address for everything, and Vite passes on to Python what starts with
     * `/api`. A browser does not let a page read answers from another address without permission.
     */
    proxy: { "/api": ENGINE },
  },
});

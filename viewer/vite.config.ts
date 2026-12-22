import { defineConfig } from "vite";

const ENGINE = "http://127.0.0.1:8770";

const PORT = 8771;

export default defineConfig({
  preview: { port: PORT },
  server: {
    host: "127.0.0.1",
    port: PORT,
    strictPort: true,
    proxy: { "/api": ENGINE },
  },
});

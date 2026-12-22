import { defineConfig } from "vite";

const ENGINE = "http://127.0.0.1:8770";

export default defineConfig({
  server: {
    host: "127.0.0.1",
    port: 8771,
    strictPort: true,
    proxy: { "/api": ENGINE },
  },
});

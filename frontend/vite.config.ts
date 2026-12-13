import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      "/health": "http://127.0.0.1:8000",
      "/compare": {
        target: "http://127.0.0.1:8000",
        bypass(req) {
          // Em dev, GET /compare serve a SPA do Vite; POST /compare vai para o FastAPI
          if (req.method === "GET") {
            return "/index.html";
          }
        },
      },
    },
  },
});

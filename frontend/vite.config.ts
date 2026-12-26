import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  // In development the page comes from Vite and the API from FastAPI on port 8000.
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});

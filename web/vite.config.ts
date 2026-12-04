import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In development the API runs separately on :8000 (`make serve`); these paths go to it.
const api = ["/kpis", "/exceptions", "/items", "/migration", "/filters", "/health"];

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: Object.fromEntries(api.map((p) => [p, "http://localhost:8000"])),
  },
});

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
export default defineConfig({ plugins: [react()], base: "./", build: { outDir: process.env.VERCEL ? "dist" : "../web", emptyOutDir: true },
  server: { proxy: { "/api": "http://127.0.0.1:8000" } } });

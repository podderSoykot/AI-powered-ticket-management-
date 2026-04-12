import react from "@vitejs/plugin-react-swc";
import { defineConfig, loadEnv } from "vite";

/** Baked into production builds when `VITE_API_BASE` is unset (Vercel/CI). */
const DEFAULT_PRODUCTION_API_ORIGIN = "https://ai-ticket-8bpb.onrender.com";

export default defineConfig(({ mode }) => {
  const root = process.cwd();
  const fileEnv = loadEnv(mode, root, "");
  const fromProcess = (process.env.VITE_API_BASE ?? "").trim();
  const fromFile = (fileEnv.VITE_API_BASE ?? "").trim();
  const explicit = fromProcess || fromFile;
  const apiOrigin =
    explicit ||
    (mode === "production" ? DEFAULT_PRODUCTION_API_ORIGIN : "");

  const proxyTarget =
    (fileEnv.VITE_DEV_PROXY_TARGET ?? process.env.VITE_DEV_PROXY_TARGET ?? "")
      .trim()
      .replace(/\/$/, "") || "http://127.0.0.1:8000";

  return {
    plugins: [react()],
    define: {
      __API_ORIGIN__: JSON.stringify(apiOrigin),
    },
    server: {
      port: 5173,
      proxy: {
        "/api": {
          target: proxyTarget,
          changeOrigin: true,
        },
      },
    },
  };
});

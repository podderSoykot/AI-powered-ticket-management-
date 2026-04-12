# Deploy the frontend on Vercel

If the app shows **“Could not reach the API”**, the browser build almost always has a wrong or missing API base, or the **Render** API is rejecting the browser **Origin** (CORS).

## 1. Vercel project settings

**Option A — Recommended (subfolder as project root)**  

1. **Settings → General → Root Directory** = `Frontend`  
2. **Build & Development Settings**  
   - Framework Preset: **Vite** (auto-detect is fine)  
   - Build Command: `npm run build`  
   - Output Directory: `dist`  
   - Install Command: `npm ci` or `npm install`

**Option B — Repository root as project root**  

Leave Root Directory empty and use the **root `vercel.json`** in this repo (`installCommand` / `buildCommand` / `outputDirectory` point at `Frontend/`).

After changing Root Directory, trigger a **new deployment**.

## 2. Environment variable (required for production)

**Settings → Environment Variables**

| Name            | Value (example) | Environments   |
|-----------------|-------------------|----------------|
| `VITE_API_BASE` | `https://YOUR-SERVICE.onrender.com` | **Production** and **Preview** (or “All”) |

Rules:

- **No trailing slash** on the URL.  
- **No** `/api` or `/api/v1` suffix — paths already include `/api/v1/...`.

Then **Redeploy** (Deployments → … → Redeploy). Vite only bakes `VITE_*` into the bundle at **build** time.

## 3. API (Render) CORS

The browser sends `Origin: https://…vercel.app`. Your FastAPI app must allow it.

On **Render**, set (see root `.env.example`):

- `CORS_ORIGINS` — include `https://ai-powered-ticket-management.vercel.app` (and `http://localhost:5173` for local). Comma-separated, no spaces unless intentional.  
- `CORS_ORIGIN_REGEX` — leave **unset** to use the default in `app/core/config.py` (allows typical `*.vercel.app` preview URLs), or set an explicit regex. **Do not** set it to an empty string unless you intend to disable regex-based origins.

Restart / redeploy the API after changing env.

## 4. Quick checks

1. Open the live site → DevTools → **Network** → any failed request: confirm the request URL starts with your Render host, not `https://…vercel.app/api/...`.  
2. If the URL is correct but the request is **(blocked:cors)** or fails with no response body, fix **CORS** on Render.  
3. If the URL is still `…vercel.app/api/...`, **`VITE_API_BASE` was missing at build** — fix env and redeploy the **frontend**.

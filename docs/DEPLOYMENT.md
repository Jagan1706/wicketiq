# Deploying WicketIQ Live (Render Blueprint)

Yes — for the assessment's **"live link"** evaluation (including the 50-client WebSocket test), you need a publicly reachable `https://` + `wss://` deployment.

---

## Option A: 1-Click Deploy on Render (Recommended)

A [render.yaml](../render.yaml) Blueprint is included in the repository root.

1. **Push this repository to GitHub:**
   ```powershell
   git remote add origin https://github.com/<your-username>/wicketiq.git
   git push -u origin master
   ```
2. **In Render Dashboard:**
   - Click **New +** → **Blueprint**
   - Connect your GitHub repository (`wicketiq`)
   - Render will automatically provision:
     - `wicketiq-postgres` (PostgreSQL)
     - `wicketiq-redis` (Redis for Pub/Sub & rate limiting)
     - `wicketiq-backend` (FastAPI + WebSocket + `demo` simulator)
     - `wicketiq-frontend` (Next.js PWA)
3. **Set Secrets & URLs:**
   - On `wicketiq-backend`, set `GEMINI_API_KEY` (optional; falls back to deterministic grounded stats if blank).
   - Note: Render's `fromDatabase` connection string starts with `postgresql://`. In `backend/app/database/session.py`, ensure `DATABASE_URL` uses `postgresql+asyncpg://` if Render injects `postgresql://` (handled automatically in `config.py` / `session.py` or by setting `DATABASE_URL` with `+asyncpg`).
   - On `wicketiq-frontend`, verify `NEXT_PUBLIC_API_URL` (`https://<your-backend>.onrender.com`) and `NEXT_PUBLIC_WS_URL` (`wss://<your-backend>.onrender.com`), then trigger a manual deploy if your service name differs from `wicketiq-backend`.

---

## Option B: Docker Compose (VPS / Cloud VM)

```powershell
docker-compose up --build -d
```
- Frontend: `http://<server-ip>:3000`
- Backend: `http://<server-ip>:8000`
- Prometheus: `http://<server-ip>:9090`
- Grafana: `http://<server-ip>:3001`

---

## Verify Your Live Link
```powershell
Invoke-RestMethod https://<your-backend>.onrender.com/api/health
# Expected: @{status=ok}
```
Open `https://<your-frontend>.onrender.com` and confirm the status badge shows **LIVE**.

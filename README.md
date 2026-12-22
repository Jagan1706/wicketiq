# WicketIQ — The Intelligent Cricket Universe

> *Every ball tells a story. Every decision changes the game.*

WicketIQ is an AI-powered, real-time cricket intelligence and fan engagement platform built with **Next.js (TypeScript, Tailwind CSS, Framer Motion, Recharts)**, **FastAPI**, **WebSockets**, **PostgreSQL**, **Redis Pub/Sub**, **Scikit-learn**, and **Google Gemini**.

---

## Live Deployment

- **Live Web App (Frontend):** https://wicketiq-frontend-production.up.railway.app/
- **Live Backend API:** https://wicketiq-backend-production.up.railway.app
- **Interactive Swagger Docs:** https://wicketiq-backend-production.up.railway.app/docs
- **Health Check:** https://wicketiq-backend-production.up.railway.app/api/health

---

## Screenshots

### 1. Live Match Centre & AI Win-Probability HUD
![Live Scoreboard](docs/screenshots/live-scoreboard.png)

### 2. Cricket Intelligence (Wagon Wheel, Pitch Map & Over Progression)
![Cricket Intelligence](docs/screenshots/intelligence.png)

### 3. AI Prediction Lab (Scikit-learn) & Predict & Win
![AI Prediction Lab](docs/screenshots/predict-ml.png)

### 4. CricketGPT — Grounded Match Q&A
![CricketGPT](docs/screenshots/cricketgpt.png)

---

## Demo Data & Quick Testing

### Demo Accounts
- **Admin:** `admin@wicketiq.ai` / `admin123` *(unlocks the **Simulate Ball** button in the navbar & `POST /api/matches/{id}/simulate`)*
- **Fan:** Sign up directly in the UI via **Sign In / Join**

### Sample Live API Calls (PowerShell)
```powershell
# 1. Health Check
Invoke-RestMethod https://wicketiq-backend-production.up.railway.app/api/health
# Output: @{status=ok}

# 2. Live Matches & Scoreboard
Invoke-RestMethod https://wicketiq-backend-production.up.railway.app/api/matches

# 3. Ball-by-ball feed since sequence 0
Invoke-RestMethod "https://wicketiq-backend-production.up.railway.app/api/matches/demo/balls?since=0"

# 4. Ask CricketGPT (strictly grounded in live DB stats)
Invoke-RestMethod -Method Post `
  -Uri https://wicketiq-backend-production.up.railway.app/api/matches/demo/ask `
  -ContentType "application/json" `
  -Body '{"question":"Who is the top scorer?"}'
```

---

## Architecture & Key Engineering Highlights
- **Sub-Second WebSocket Hub (`/ws?matchId=demo&since=<seq>`):** Subscribes a per-connection buffer queue *before* reading missed balls from the database, replays every missed delivery in ascending `seq` order, deduplicates the buffer, and streams live events with exponential-backoff reconnect on the client.
- **Single-Compute Telemetry Fan-Out:** Scikit-learn win probability, leaderboard standings, and Moment Finder updates are computed once on the server and pushed over WebSocket `telemetry` frames—eliminating client REST polling storms.
- **Zero-Hallucination CricketGPT:** Computes exact statistics via SQLAlchemy queries before prompting Gemini (`google-genai`), with a deterministic grounded fallback and strict refusal of unsupported questions.
- **Predict & Win + FanVerse Chat:** Over-locked predictions (`10` exact / `3` adjacent / `0` other), `5 msgs / 10s` sliding-window rate limit (`HTTP 429`), and AI abuse moderation (`HTTP 422`).
- **PWA & Offline Scorecard:** Service worker + `localStorage` fallback cache + Web Speech API voice queries.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for deep dives.

---

## Verified Test Results

- **Backend Pytest (`cd backend; .\.venv\Scripts\pytest.exe -v`):** `4 passed`
  - Unit tests (overs formatting, run rate, prediction bucket scoring)
  - API contract, JWT/RBAC (`fan` vs `admin`), prediction locking & duplicates, chat `422` moderation & `429` rate limit, CricketGPT grounding & refusal
  - **50 concurrent WebSocket clients** receiving a live simulated ball in **< 1 second** + reconnect `since` replay
- **Frontend Playwright E2E (`cd frontend; npx playwright test`):** `6 passed` across **Desktop Chrome** and **Mobile Chrome (Pixel 7)**
- **Frontend TypeScript & Build (`npx tsc --noEmit; npm run build`):** `0 errors`

---

## Running Locally (Windows PowerShell)

### 0. Environment Setup
Copy `.env.example` to `.env` and set your secrets (`SECRET_KEY`, optional `GEMINI_API_KEY`, `DATABASE_URL`, `REDIS_URL`):
```powershell
Copy-Item .env.example .env
```

### Backend
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### Frontend
```powershell
cd frontend
npm run dev
```
Open http://localhost:3000.

---

## Feature Status

| Module / Requirement | Status | Notes |
|---|---|---|
| Auth & Roles (`fan`, `admin`) | Complete | `bcrypt` + JWT, server-enforced RBAC |
| Live Match Centre & Ball Simulator | Complete | Always-live `demo` match (15s/ball), monotonic `seq` |
| WebSocket Hub & Reconnect Replay | Complete | `/ws?matchId=demo&since=<seq>`, 50-client test `< 1s` |
| Redis Pub/Sub Scale-Out | Complete | `redis.asyncio` with automatic in-memory fallback |
| Predict & Win + Leaderboard | Complete | `0-5`, `6-10`, `11+`, over-locking, 10/3/0 scoring |
| FanVerse Chat + Moderation | Complete | 5 msgs / 10s rate limit (`429`), abuse filter (`422`) |
| CricketGPT & AI Commentary | Complete | Grounded in DB stats, async commentary, 3-highlight summary |
| Scikit-learn ML Prediction Lab | Complete | Win probability, next-over runs, projected total, momentum |
| Cricket Intelligence & Moment Finder | Complete | Wagon wheel, pitch map, over progression, highlights |
| PWA, Offline Scorecard & Voice Ask | Complete | Service worker, `localStorage` cache, Web Speech API |

---

## AI Usage Log
- **AI Coding Assistant (Antigravity):** Used for architecture scaffolding, FastAPI/Next.js implementation, test generation, Railway deployment troubleshooting, and documentation.
- **Runtime AI (Google Gemini `gemini-2.5-flash` via `google-genai`):** Used for async ball-by-ball commentary, chat moderation, and grounded CricketGPT Q&A (with deterministic Python/SQLAlchemy fallback when `GEMINI_API_KEY` is unset). All match statistics are computed in Python/SQL before prompting; all code and tests were verified locally and in CI.

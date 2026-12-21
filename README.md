# WicketIQ — The Intelligent Cricket Universe

> *Every ball tells a story. Every decision changes the game.*

WicketIQ is an AI-powered, real-time cricket intelligence and fan engagement platform built with **Next.js (TypeScript, Tailwind CSS, Framer Motion, Recharts)**, **FastAPI**, **SQLAlchemy**, **PostgreSQL / SQLite**, **Redis**, **Celery**, **Scikit-learn**, and **Google Gemini**.

---

## Development Progress Checklist

- [x] **Stage 1:** Project setup and environment configuration
- [x] **Stage 2:** PostgreSQL/SQLAlchemy database models & Alembic configuration
- [x] **Stage 3:** Authentication, JWT access/refresh tokens, and `fan`/`admin` RBAC
- [x] **Stage 4:** Cricket match engine and always-live `demo` ball simulator
- [x] **Stage 5:** Score calculation and persistent sequenced ball feed
- [x] **Stage 6:** WebSocket hub, exponential backoff reconnect, and missed-ball replay
- [x] **Stage 7:** Redis Pub/Sub & sliding-window rate limiting (with memory fallback)
- [x] **Stage 8:** Predict & Win (over-locking, 10/3/0 scoring, leaderboard, achievements)
- [x] **Stage 9:** FanVerse real-time chat, emoji reactions, rate limit (5/10s), AI moderation (HTTP 422)
- [x] **Stage 10:** Grounded CricketGPT (`POST /api/matches/{id}/ask`) & async AI commentary
- [x] **Stage 11:** Scikit-learn ML Prediction Lab (win probability, next-over runs, momentum)
- [x] **Stage 12:** Cricket Intelligence (wagon wheel, pitch map, batting/bowling analytics)
- [x] **Stage 13:** Moment Finder timeline, AI innings highlights, and wicket notifications
- [x] **Stage 14:** Futuristic Next.js PWA frontend (dark + electric green + glassmorphism)
- [x] **Stage 15:** Full frontend/backend REST & WebSocket integration
- [x] **Stage 16:** PWA manifest, offline scorecard cache, and Voice Ask
- [x] **Stage 17:** Automated tests (including 50-client WebSocket fan-out), Docker, CI/CD, and docs

---

## Running Locally (Windows PowerShell)

### 1. Backend (FastAPI + Always-Live Simulator)
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 2. Frontend (Next.js PWA)
```powershell
cd frontend
npm run dev
```
Open `http://localhost:3000`.

### 3. Docker Compose (PostgreSQL + Redis + Celery + Prometheus + Grafana)
```powershell
docker-compose up --build
```

---

## Running Tests
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

# WicketIQ — The Intelligent Cricket Universe

> *Every ball tells a story. Every decision changes the game.*

WicketIQ is an AI-powered, real-time cricket intelligence and fan engagement platform built with **Next.js (TypeScript, Tailwind CSS, Framer Motion, Recharts)**, **FastAPI**, **PostgreSQL**, **Redis**, **Celery**, **Scikit-learn**, and **Google Gemini**.

---

## Development Progress Checklist

- [x] **Stage 1:** Project setup and environment configuration
- [ ] **Stage 2:** PostgreSQL database, SQLAlchemy and migrations
- [ ] **Stage 3:** Authentication, JWT, user profiles and admin/fan roles
- [ ] **Stage 4:** Cricket match engine and ball simulator
- [ ] **Stage 5:** Score calculation and persistent ball feed
- [ ] **Stage 6:** WebSocket hub, reconnect and replay
- [ ] **Stage 7:** Redis Pub/Sub and distributed realtime infrastructure
- [ ] **Stage 8:** Prediction system and leaderboard
- [ ] **Stage 9:** FanVerse chat and AI moderation
- [ ] **Stage 10:** Gemini integration and CricketGPT
- [ ] **Stage 11:** Scikit-learn prediction engine
- [ ] **Stage 12:** Cricket analytics and player intelligence
- [ ] **Stage 13:** Moment Finder and notifications
- [ ] **Stage 14:** Futuristic Next.js frontend
- [ ] **Stage 15:** Frontend/backend integration
- [ ] **Stage 16:** PWA and offline support
- [ ] **Stage 17:** Testing, Docker, deployment and documentation

---

## Stage 1 Quick Start (Windows PowerShell)

### Backend (FastAPI)

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

Verify health endpoint:
```powershell
Invoke-RestMethod http://localhost:8000/api/health
# Expected: @{status=ok}
```

Run backend tests:
```powershell
cd backend
.\.venv\Scripts\pytest
```

### Frontend (Next.js)

```powershell
cd frontend
npm run dev
```

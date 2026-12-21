# WicketIQ Architecture & Engineering Walkthrough

## 1. System Architecture

```mermaid
flowchart LR
  Client["Next.js 16 PWA\n(Mobile-first, Offline Cache)"] <-->|REST + JWT| API["FastAPI Gateway"]
  Client <-->|WebSocket /ws?matchId&since| Hub["WebSocket Hub"]
  Sim["Ball Simulator\n(demo every 2.8s)"] --> Engine["Match & Score Engine"]
  Engine --> DB[("PostgreSQL / SQLite\nSource of Truth")]
  Engine --> Bus["Redis Pub/Sub\n(with Memory Fallback)"]
  Bus --> Hub
  Engine -.->|Async Non-Blocking| AI["Gemini AI + Grounded Fallback"]
  API --> ML["Scikit-learn ML Engine"]
  API --> DB
  API --> Bus
```

## 2. How a Reconnecting Fan Gets Missed Balls Without Duplicates
1. The client tracks the highest `seq` received in `lastSeqRef`.
2. On disconnect, the client reconnects with exponential backoff (`1s -> 2s -> 4s -> 8s -> 15s max`) to `/ws?matchId=demo&since=<lastSeq>`.
3. On the server (`WebSocketHub.handle_connection`):
   - **Step 1**: Subscribe a per-connection buffer queue to `match:<id>:events` **before** querying the database.
   - **Step 2**: Query `balls` where `match_id = id AND seq > since` ordered by `seq ASC` and send each missed ball, updating `last_sent_seq`.
   - **Step 3**: Drain the buffer queue, skipping any event with `seq <= last_sent_seq` (strict deduplication).
   - **Step 4**: Stream live events from the queue, continuing to enforce `seq > last_sent_seq`.

## 3. How We Stop CricketGPT From Inventing Statistics
- **Zero-trust LLM prompting**: The LLM never queries or guesses match state on its own.
- `gather_verified_match_facts()` runs deterministic SQLAlchemy queries against `matches`, `innings`, `player_stats`, and `balls`.
- Only those verified numbers are passed to Gemini (`google-genai`), with explicit instructions to refuse any question not answerable from the JSON payload.
- Unanswerable/off-topic queries (e.g., weather, salaries, ticket prices) are rejected cleanly, and when `GEMINI_API_KEY` is unset, `_deterministic_grounded_answer()` computes exact answers directly from the verified DB facts.

## 4. What Breaks First at 100,000 Concurrent Fans (And How to Scale)
1. **Single-process WebSocket memory & file descriptors**: A single FastAPI/Uvicorn process hits OS socket limits and event-loop saturation around 10k–30k concurrent WebSockets.
   - *Fix*: Run multiple stateless WebSocket gateway pods behind a Layer-4/7 load balancer (NGINX/ALB/Envoy) fanned out via **Redis Pub/Sub** (already implemented in `realtime_bus.py`).
2. **Database read/write contention on `balls` & `predictions`**: 100k fans hitting `GET /balls` on reconnect storm or submitting predictions in the 10-second window before an over locks.
   - *Fix*: Serve `GET /balls` and `GET /matches` from Redis read-through cache, use PgBouncer connection pooling, and queue prediction writes if needed.
3. **JSON serialization overhead**: Serializing the same ball payload 100,000 times wastes CPU.
   - *Fix*: Pre-serialize the ball JSON string once per match event and broadcast the raw string across sockets.

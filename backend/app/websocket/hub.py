"""WebSocket hub with safe replay-to-live handoff, buffering, and deduplication."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect
from prometheus_client import Gauge

from app.core.logging import logger
from app.services.realtime_bus import realtime_bus

ACTIVE_WS_CONNECTIONS = Gauge(
    "wicketiq_ws_connections",
    "Number of active WebSocket connections",
)


def match_channel(match_id: str) -> str:
    """Return Pub/Sub channel name for a match."""
    return f"match:{match_id}:events"


class WebSocketHub:
    """Manages per-match WebSocket clients with sequence-based replay and live fan-out."""

    async def handle_connection(
        self,
        websocket: WebSocket,
        match_id: str,
        since_seq: int,
        fetch_missed_balls: Callable[[str, int], Awaitable[list[dict[str, Any]]]],
    ) -> None:
        """Accept WebSocket, replay missed balls in order, and stream live events."""
        await websocket.accept()
        ACTIVE_WS_CONNECTIONS.inc()
        channel = match_channel(match_id)

        # Step 1: Subscribe BEFORE reading DB so no live events are lost during replay
        queue = realtime_bus.subscribe_local(channel)
        last_sent_seq = since_seq

        try:
            # Step 2: Replay all persisted balls with seq > since_seq in ascending order
            missed_balls = await fetch_missed_balls(match_id, since_seq)
            for ball_event in missed_balls:
                seq = int(ball_event.get("seq", 0))
                if seq > last_sent_seq:
                    await websocket.send_json(ball_event)
                    last_sent_seq = seq

            # Step 3: Drain any buffered live events, deduplicating by seq
            while not queue.empty():
                event = queue.get_nowait()
                if event.get("type") == "ball":
                    seq = int(event.get("seq", 0))
                    if seq <= last_sent_seq:
                        continue
                    last_sent_seq = seq
                await websocket.send_json(event)

            # Step 4: Live streaming loop + client heartbeat/ping listener
            async def receiver() -> None:
                while True:
                    msg = await websocket.receive_text()
                    if msg == "ping":
                        await websocket.send_json({"type": "pong"})

            async def sender() -> None:
                nonlocal last_sent_seq
                while True:
                    event = await queue.get()
                    if event.get("type") == "ball":
                        seq = int(event.get("seq", 0))
                        if seq <= last_sent_seq:
                            continue
                        last_sent_seq = seq
                    await websocket.send_json(event)

            recv_task = asyncio.create_task(receiver())
            send_task = asyncio.create_task(sender())
            done, pending = await asyncio.wait(
                [recv_task, send_task],
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()
            for task in done:
                exc = task.exception()
                if exc and not isinstance(exc, WebSocketDisconnect):
                    raise exc

        except WebSocketDisconnect:
            pass
        except Exception as exc:
            logger.warning("ws_connection_error", match_id=match_id, error=str(exc))
        finally:
            realtime_bus.unsubscribe_local(channel, queue)
            ACTIVE_WS_CONNECTIONS.dec()


ws_hub = WebSocketHub()

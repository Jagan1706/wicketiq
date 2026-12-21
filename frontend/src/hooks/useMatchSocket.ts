"use client";

import { useEffect, useRef, useState } from "react";
import { WS_BASE } from "@/services/api";
import type {
  BallEvent,
  ChatMessage,
  LeaderboardEntry,
  MLPrediction,
  MomentsData,
} from "@/types/wicketiq";

export type ConnectionState = "connecting" | "live" | "reconnecting" | "offline";

export interface TelemetryPayload {
  ml: MLPrediction;
  leaderboard: LeaderboardEntry[];
  moments: MomentsData;
}

export function useMatchSocket(
  matchId: string,
  initialSeq: number,
  onBall: (ball: BallEvent) => void,
  onChat: (msg: ChatMessage) => void,
  onTelemetry?: (telemetry: TelemetryPayload) => void
) {
  const [status, setStatus] = useState<ConnectionState>("connecting");
  const lastSeqRef = useRef<number>(initialSeq);
  const onBallRef = useRef(onBall);
  const onChatRef = useRef(onChat);
  const onTelemetryRef = useRef(onTelemetry);

  useEffect(() => {
    onBallRef.current = onBall;
    onChatRef.current = onChat;
    onTelemetryRef.current = onTelemetry;
  }, [onBall, onChat, onTelemetry]);

  useEffect(() => {
    lastSeqRef.current = initialSeq;
  }, [matchId, initialSeq]);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    let heartbeatTimer: ReturnType<typeof setInterval> | null = null;
    let attempt = 0;
    let unmounted = false;

    const connect = () => {
      if (unmounted) return;
      setStatus(attempt === 0 ? "connecting" : "reconnecting");
      const url = `${WS_BASE}/ws?matchId=${encodeURIComponent(matchId)}&since=${lastSeqRef.current}`;
      ws = new WebSocket(url);

      ws.onopen = () => {
        if (unmounted) return;
        attempt = 0;
        setStatus("live");
        heartbeatTimer = setInterval(() => {
          if (ws?.readyState === WebSocket.OPEN) {
            ws.send("ping");
          }
        }, 15000);
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === "ball") {
            const seq = Number(data.seq ?? 0);
            if (seq > lastSeqRef.current) {
              lastSeqRef.current = seq;
              onBallRef.current(data as BallEvent);
            }
          } else if (data.type === "chat" && data.message) {
            onChatRef.current(data.message as ChatMessage);
          } else if (data.type === "telemetry" && onTelemetryRef.current) {
            onTelemetryRef.current({
              ml: data.ml,
              leaderboard: data.leaderboard,
              moments: data.moments,
            });
          }
        } catch {
          // ignore malformed frames
        }
      };

      ws.onclose = () => {
        if (heartbeatTimer) clearInterval(heartbeatTimer);
        if (unmounted) return;
        setStatus(navigator.onLine ? "reconnecting" : "offline");
        const delayMs = Math.min(1000 * Math.pow(2, attempt), 15000);
        attempt += 1;
        retryTimer = setTimeout(connect, delayMs);
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      unmounted = true;
      if (retryTimer) clearTimeout(retryTimer);
      if (heartbeatTimer) clearInterval(heartbeatTimer);
      ws?.close();
    };
  }, [matchId]);

  return { connectionState: status };
}

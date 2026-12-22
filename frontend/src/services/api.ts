import type {
  BallEvent,
  ChatMessage,
  LeaderboardEntry,
  MLPrediction,
  MatchIntelligence,
  MatchSummary,
  MomentsData,
  PredictionRecord,
  User,
} from "@/types/wicketiq";

function resolveApiBase(): string {
  const envUrl = process.env.NEXT_PUBLIC_API_URL?.replace(/^["']|["']$/g, "").trim();
  if (envUrl && !envUrl.includes("localhost") && !envUrl.includes("127.0.0.1")) {
    return envUrl;
  }
  if (typeof window !== "undefined" && window.location.hostname.endsWith(".up.railway.app")) {
    return "https://wicketiq-backend-production.up.railway.app";
  }
  return envUrl || "http://localhost:8000";
}

function resolveWsBase(): string {
  const envWs = process.env.NEXT_PUBLIC_WS_URL?.replace(/^["']|["']$/g, "").trim();
  if (envWs && !envWs.includes("localhost") && !envWs.includes("127.0.0.1")) {
    return envWs;
  }
  if (typeof window !== "undefined" && window.location.hostname.endsWith(".up.railway.app")) {
    return "wss://wicketiq-backend-production.up.railway.app";
  }
  return envWs || "ws://localhost:8000";
}

export const API_BASE = resolveApiBase();
export const WS_BASE = resolveWsBase();

async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });
  if (!res.ok) {
    if (res.status === 401 && token && typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("wicketiq:unauthorized"));
    }
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      // ignore parse error
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  signup: (email: string, password: string, name: string, favorite_team?: string) =>
    apiFetch<{ token: string; user: User }>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify({ email, password, name, favorite_team }),
    }),

  login: (email: string, password: string) =>
    apiFetch<{ token: string; user: User }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  getMatches: () => apiFetch<MatchSummary[]>("/api/matches"),

  getBallsSince: (matchId: string, since: number) =>
    apiFetch<{ balls: BallEvent[] }>(`/api/matches/${matchId}/balls?since=${since}`),

  getIntelligence: (matchId: string) =>
    apiFetch<MatchIntelligence>(`/api/matches/${matchId}/intelligence`),

  getMLPredictions: (matchId: string) =>
    apiFetch<MLPrediction>(`/api/matches/${matchId}/ml-predictions`),

  getMoments: (matchId: string) =>
    apiFetch<MomentsData>(`/api/matches/${matchId}/moments`),

  getLeaderboard: (matchId: string) =>
    apiFetch<LeaderboardEntry[]>(`/api/matches/${matchId}/leaderboard`),

  getMyPredictions: (matchId: string, token: string) =>
    apiFetch<PredictionRecord[]>(`/api/matches/${matchId}/predictions/me`, {}, token),

  submitPrediction: (
    matchId: string,
    innings: number,
    over: number,
    bucket: "0-5" | "6-10" | "11+",
    token: string
  ) =>
    apiFetch<PredictionRecord>(
      `/api/matches/${matchId}/predictions`,
      {
        method: "POST",
        body: JSON.stringify({ innings, over, bucket }),
      },
      token
    ),

  getChat: (matchId: string) =>
    apiFetch<ChatMessage[]>(`/api/matches/${matchId}/chat`),

  postChat: (matchId: string, text: string, token: string, team_flair?: string) =>
    apiFetch<ChatMessage>(
      `/api/matches/${matchId}/chat`,
      {
        method: "POST",
        body: JSON.stringify({ text, team_flair }),
      },
      token
    ),

  reactChat: (matchId: string, messageId: number, emoji: string, token: string) =>
    apiFetch<ChatMessage>(
      `/api/matches/${matchId}/chat/${messageId}/react`,
      {
        method: "POST",
        body: JSON.stringify({ emoji }),
      },
      token
    ),

  askMatch: (matchId: string, question: string) =>
    apiFetch<{ answer: string; grounded: boolean; sources: string[] }>(
      `/api/matches/${matchId}/ask`,
      {
        method: "POST",
        body: JSON.stringify({ question }),
      }
    ),

  simulateBall: (matchId: string, token: string, count = 1) =>
    apiFetch<{ simulated: number }>(
      `/api/matches/${matchId}/simulate`,
      {
        method: "POST",
        body: JSON.stringify({ count }),
      },
      token
    ),
};

export interface User {
  id: string;
  email: string;
  name: string;
  role: "fan" | "admin";
  favorite_team?: string | null;
}

export interface InningsSummary {
  innings_number: number;
  batting_team: string;
  bowling_team: string;
  runs: number;
  wickets: number;
  legal_balls: number;
  overs: string;
  run_rate: number;
  extras: number;
  is_completed: boolean;
}

export interface MatchSummary {
  id: string;
  title: string;
  team_a: string;
  team_b: string;
  team_a_short: string;
  team_b_short: string;
  venue: string;
  overs_limit: number;
  status: string;
  current_innings: number;
  batting_team: string;
  bowling_team: string;
  target_runs: number | null;
  latest_seq: number;
  innings: InningsSummary[];
}

export interface BallEvent {
  type?: "ball";
  id: number;
  match_id: string;
  innings_number: number;
  seq: number;
  over_number: number;
  ball_number: number;
  batter: string;
  non_striker: string;
  bowler: string;
  batter_runs: number;
  extras: number;
  extra_type: string | null;
  total_runs: number;
  is_wicket: boolean;
  wicket_type: string | null;
  dismissed_player: string | null;
  is_legal: boolean;
  shot_angle: number;
  shot_distance: number;
  pitch_x: number;
  pitch_y: number;
  commentary: string;
  created_at: string;
  scoreboard?: {
    runs: number;
    wickets: number;
    legal_balls: number;
    overs: string;
    run_rate: number;
    innings_number: number;
    batting_team: string;
    bowling_team: string;
    target_runs: number | null;
  };
}

export interface PredictionRecord {
  id: number;
  match_id: string;
  innings_number: number;
  over_number: number;
  bucket: "0-5" | "6-10" | "11+";
  points_awarded: number | null;
  is_scored: boolean;
  created_at: string;
}

export interface LeaderboardEntry {
  rank: number;
  user_id: string;
  name: string;
  total_points: number;
  exact_hits: number;
  adjacent_hits: number;
  total_predictions: number;
}

export interface ChatMessage {
  id: number;
  match_id: string;
  user_id: string;
  user_name: string;
  team_flair?: string | null;
  text: string;
  reactions: Record<string, number>;
  created_at: string;
}

export interface MLPrediction {
  batting_team: string;
  bowling_team: string;
  win_probability: Record<string, number>;
  next_over_predicted_runs: number;
  next_over_predicted_bucket: string;
  predicted_innings_total: number;
  momentum_score: number;
  confidence: number;
  factors: Array<{ label: string; value: string; impact: string }>;
  disclaimer: string;
}

export interface MatchIntelligence {
  batting: Array<{
    name: string;
    team: string;
    runs: number;
    balls: number;
    fours: number;
    sixes: number;
    is_out: boolean;
    strike_rate: number;
  }>;
  bowling: Array<{
    name: string;
    team: string;
    overs: string;
    runs: number;
    wickets: number;
    economy: number;
  }>;
  wagon_wheel: Array<{
    seq: number;
    batter: string;
    runs: number;
    angle: number;
    distance: number;
  }>;
  pitch_map: Array<{
    seq: number;
    bowler: string;
    x: number;
    y: number;
    runs: number;
    is_wicket: boolean;
  }>;
  over_progression: Array<{ over: string; runs: number }>;
}

export interface MomentsData {
  events: Array<{
    id: number;
    seq: number;
    event_type: string;
    title: string;
    description: string;
    created_at: string;
  }>;
  highlights: Array<{
    id: number;
    innings_number: number;
    seq: number;
    category: string;
    headline: string;
    summary: string;
  }>;
  notifications: Array<{
    id: number;
    type: string;
    title: string;
    body: string;
    created_at: string;
  }>;
}

// Browser uses same-origin proxy (next.config.js rewrites → backend).
// Server-side calls hit the backend directly.
function resolveApiUrl(): string {
  if (typeof window !== "undefined") return "";
  return process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
}

export const API_URL = resolveApiUrl();
export const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://127.0.0.1:8000";

export type TaskType = "bill_payment" | "assignment" | "meeting" | "general_todo";
export type CoveyQuadrant =
  | "Q1_URGENT_IMPORTANT"
  | "Q2_IMPORTANT_NOT_URGENT"
  | "Q3_URGENT_NOT_IMPORTANT"
  | "Q4_NOT_URGENT_NOT_IMPORTANT";

export interface Task {
  id: number;
  user_id: string;
  title: string;
  description: string | null;
  type: TaskType;
  quadrant: CoveyQuadrant | null;
  is_completed: boolean;
  start_time: string | null;
  due_date: string | null;
  created_at: string;
}

export interface DailyBrief {
  quadrants: Record<CoveyQuadrant, Task[]>;
  fixed_schedule: Task[];
  completed_history: Task[];
  progress_percent: number;
  total_tasks: number;
  completed_tasks: number;
}

async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  const url = `${API_URL}${path}`;
  try {
    return await fetch(url, init);
  } catch {
    throw new Error(
      "Cannot reach the Tasky backend. Start it with: cd backend && uvicorn app.main:app --reload --port 8000"
    );
  }
}

async function parseApiError(res: Response): Promise<string> {
  const text = await res.text();
  try {
    const json = JSON.parse(text);
    if (json.detail) {
      const detail = typeof json.detail === "string" ? json.detail : JSON.stringify(json.detail);
      if (/quota|429|rate.?limit/i.test(detail)) {
        return "Gemini API quota reached — tasks were saved using offline sorting. Try again later or enable billing at ai.google.dev/pricing.";
      }
      if (/internal server error/i.test(detail) || res.status === 500) {
        return "Something went wrong on the server. Restart the backend and try again.";
      }
      return detail.replace(/^Gemini extraction failed: /, "");
    }
  } catch {
    /* use raw text */
  }
  if (/quota|429|rate.?limit/i.test(text)) {
    return "Gemini API quota reached — try again in a minute.";
  }
  return text || `Request failed (${res.status})`;
}

export type IntakeResult = {
  tasks: Task[];
  raw_extraction: Task[];
  source: "gemini" | "local";
};

export async function intakeTasks(transcript: string, userId: string, userEmail?: string): Promise<IntakeResult> {
  const res = await apiFetch("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ transcript, user_id: userId, user_email: userEmail }),
  });
  if (!res.ok) throw new Error(await parseApiError(res));
  return res.json();
}

export async function fetchDailyBrief(userId: string): Promise<DailyBrief> {
  const res = await apiFetch(`/api/daily-brief?user_id=${userId}`, { method: "POST" });
  if (!res.ok) throw new Error(await parseApiError(res));
  return res.json();
}

export async function updateTask(taskId: number, userId: string, data: Partial<Task>) {
  const res = await apiFetch(`/api/tasks/${taskId}?user_id=${userId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(await parseApiError(res));
  return res.json();
}

export async function listTasks(userId: string): Promise<Task[]> {
  const res = await apiFetch(`/api/tasks?user_id=${userId}`);
  if (!res.ok) throw new Error(await parseApiError(res));
  return res.json();
}

export async function checkBackendHealth(): Promise<boolean> {
  try {
    const res = await apiFetch("/health");
    return res.ok;
  } catch {
    return false;
  }
}

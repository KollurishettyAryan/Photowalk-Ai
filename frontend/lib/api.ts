export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "/api";
const TOKEN_KEY = "photowalk-token";

export type User = { id: number; name: string; email: string; role?: "member" | "admin"; phone?: string | null };

export type Preferences = {
  location: string;
  customLocation: string;
  interests: string[];
  cameraType: string;
  cameraModel: string;
  lensDetails: string;
  groupSize: string;
  experience: string;
  budget: string;
};

export type AuthResult = {
  token: string;
  user: User;
  onboarding_completed: boolean;
};

export const CHAT_STORAGE_PREFIX = "photowalk-assistant-chat:";

export const tokenStore = {
  get: () => (typeof window === "undefined" ? null : window.localStorage.getItem(TOKEN_KEY)),
  set: (token: string) => window.localStorage.setItem(TOKEN_KEY, token),
  // Signing out (or an expired session) also discards any saved assistant conversation.
  clear: () => {
    window.localStorage.removeItem(TOKEN_KEY);
    Object.keys(window.sessionStorage)
      .filter((key) => key.startsWith(CHAT_STORAGE_PREFIX))
      .forEach((key) => window.sessionStorage.removeItem(key));
  },
};

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = tokenStore.get();
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init.headers as Record<string, string> | undefined),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
    });
  } catch {
    throw new ApiError("Cannot reach the PhotoWalk server. Please try again shortly.", 0);
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    const message = Array.isArray(detail)
      ? detail.map((item: { msg: string }) => item.msg.replace("Value error, ", "")).join(". ")
      : detail ?? "Something went wrong";
    throw new ApiError(message, response.status);
  }
  return response.json() as Promise<T>;
}

export type EventItem = {
  id: number;
  title: string;
  description: string;
  city: string;
  location: string;
  date: string;
  start_time: string;
  end_time: string;
  style: string;
  level: string;
  capacity: number;
  spots_left: number;
  fee: number;
  equipment: string;
  organizer: string;
  organizer_id?: number | null;
  organizer_avatar?: string | null;
  status: string;
  review_note?: string | null;
  is_sample: boolean;
  image?: string | null;
};

export type Attendee = {
  id: number;
  name: string;
  avatar: string | null;
  registered_at?: string;
  email?: string;
  phone?: string | null;
  device?: string | null;
};
export type Attendees = { full_view: boolean; going: Attendee[]; waitlist_count: number; waitlist: Attendee[] };
export type HostDetails = {
  name: string;
  email: string;
  phone: string | null;
  member_since: string;
  city: string;
  experience: string;
  camera: string | null;
  stats: HostStats;
  walks_approved: number;
  walks_denied: number;
};
export type AdminEvent = EventItem & { host: HostDetails | null };
export type AdminEvents = { counts: Record<string, number>; events: AdminEvent[] };

export type HostStats = {
  walks_hosted: number;
  upcoming_walks: number;
  walks_joined: number;
  attendance_score: number | null;
  total_attendees: number;
};

export type HostProfile = {
  id: number;
  name: string;
  avatar: string | null;
  city: string;
  member_since: string;
  stats: HostStats;
  upcoming: EventItem[];
  past: EventItem[];
};

export type EventPayload = {
  title: string;
  description: string;
  city: string;
  location: string;
  date: string;
  start_time: string;
  end_time: string;
  style: string;
  level: string;
  capacity: number;
  fee: number;
  equipment: string;
  image_url?: string | null;
};

export type PhotoSuggestion = { url: string; label: string; score: number; reasons: string[] };

export type PhotoSuggestions = {
  agent: string;
  analysis: { city: string; style: string; places: string[]; themes: string[] };
  suggestions: PhotoSuggestion[];
  chosen_by: "llm" | "rules";
  note: string;
  available: number;
  total: number;
};

export type Booking = {
  id: number;
  message?: string;
  status: "confirmed" | "waitlisted" | "cancelled";
  payment_status: "not_required" | "demo_pending" | "demo_paid";
  amount: number;
  registered_at: string;
  event: { id: number; title: string; city: string; location: string; date: string; start_time: string; style: string; is_sample: boolean; image?: string | null };
  past: boolean;
};

export type EventFilters = { q?: string; city?: string; style?: string; level?: string; price?: string; sort?: string; limit?: string };

export type Recommendation = { event: EventItem; score: number; reasons: string[] };
export type DiscoveryResult = {
  message: string;
  city: string | null;
  used_llm: boolean;
  recommendations: Recommendation[];
};

export type Advice = {
  style: string;
  time_of_day: string;
  camera: { camera_type: string; model: string; experience: string; known: boolean };
  equipment: string[];
  tips: string[];
  settings: string;
  themes: string[];
  challenge: string;
  answer: string | null;
  answer_source: "ai" | "rules" | null;
};

export type SafetyFlag = { severity: "block" | "warn"; field: string; message: string };
export type SafetyResult = { verdict: "clear" | "needs_review" | "blocked"; flags: SafetyFlag[]; can_publish: boolean };
export type PlanResult = {
  draft: Record<string, string | number | null>;
  stated: string[];
  suggested: string[];
  missing: { field: string; question: string }[];
  safety: SafetyResult;
  notice: string;
};

export type EventMatch = {
  agent: string;
  event_id: number;
  score: number;
  verdict: string;
  summary: string;
  summary_source: "ai" | "rules";
  strengths: string[];
  considerations: string[];
  guidelines: string[];
};

export type RegistrationCheck = {
  can_register: boolean;
  reason: string | null;
  spots_left: number;
  would_be: "confirmed" | "waitlisted";
  fee: number;
  payment: "not_required" | "demo_pending";
};

export type AgentStep = { agent: string; status: "ok" | "error"; note: string };
export type AdminRun = { id: number; agent: string; task: string; input: string; output: string; status: "success" | "error"; created_at: string };
export type AdminLogs = { agents: { agent: string; runs: number; success: number; last_run: string | null }[]; runs: AdminRun[] };
export type EvalScenario = { id: string; agent: string; metric: string; description: string; passed: boolean; detail: string };
export type EvalReport =
  | { available: false }
  | { available: true; generated_at: string; llm: string; total: number; passed: number; metrics: Record<string, { passed: number; total: number }>; scenarios: EvalScenario[] };

export type AskResult = {
  intent: string;
  reply: string;
  steps: AgentStep[];
  errors: string[];
  data: {
    discovery?: DiscoveryResult;
    registration?: { event_id: number } | null;
    focus_event_id?: number | null;
    pending_event_id?: number | null;
    booking?: { id: number; status: "confirmed" | "waitlisted" } | null;
  };
};

export const api = {
  adminLogs: (agent?: string) => request<AdminLogs>(`/admin/logs${agent ? `?agent=${encodeURIComponent(agent)}` : ""}`),
  adminEvaluations: () => request<EvalReport>("/admin/evaluations"),
  adminEvents: (status = "") => request<AdminEvents>(`/admin/events${status ? `?status=${status}` : ""}`),
  approveEvent: (id: number) => request<EventItem>(`/admin/events/${id}/approve`, { method: "POST" }),
  denyEvent: (id: number, reason: string) =>
    request<EventItem>(`/admin/events/${id}/deny`, { method: "POST", body: JSON.stringify({ reason }) }),
  getAttendees: (id: number | string) => request<Attendees>(`/events/${encodeURIComponent(String(id))}/attendees`),
  ask: (message: string, eventId?: number | string | null, pendingEventId?: number | null) =>
    request<AskResult>("/agents/ask", {
      method: "POST",
      body: JSON.stringify({ message, event_id: eventId ? Number(eventId) : null, pending_event_id: pendingEventId ?? null }),
    }),
  registrationCheck: (id: number | string) => request<RegistrationCheck>(`/events/${id}/registration-check`),
  planEvent: (idea: string) => request<PlanResult>("/agents/plan-event", { method: "POST", body: JSON.stringify({ idea }) }),
  safetyCheck: (draft: Record<string, unknown>) =>
    request<SafetyResult>("/agents/safety-check", { method: "POST", body: JSON.stringify({ draft }) }),
  photographyAdvice: (eventId?: number | string, question = "") =>
    request<Advice>("/agents/photography-advice", {
      method: "POST",
      body: JSON.stringify({ event_id: eventId === undefined ? null : Number(eventId), question }),
    }),
  discover: (query = "") =>
    request<DiscoveryResult>("/agents/discover", { method: "POST", body: JSON.stringify({ query }) }),
  listEvents: (filters: EventFilters) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => value && params.set(key, value));
    return request<{ events: EventItem[] }>(`/events?${params}`);
  },
  getEvent: (id: string) => request<EventItem>(`/events/${encodeURIComponent(id)}`),
  eventMatch: (eventId: number | string) =>
    request<EventMatch>("/agents/event-match", { method: "POST", body: JSON.stringify({ event_id: Number(eventId) }) }),
  registerForEvent: (id: number | string, phone?: string) =>
    request<Booking>(`/events/${id}/register`, { method: "POST", ...(phone ? { body: JSON.stringify({ phone }) } : {}) }),
  listBookings: () => request<{ bookings: Booking[] }>("/bookings"),
  cancelBooking: (id: number) => request<Booking>(`/bookings/${id}/cancel`, { method: "POST" }),
  createEvent: (payload: EventPayload) =>
    request<EventItem>("/events", { method: "POST", body: JSON.stringify(payload) }),
  updateEvent: (id: number | string, payload: EventPayload) =>
    request<EventItem>(`/events/${id}`, { method: "PUT", body: JSON.stringify(payload) }),
  myEvents: () => request<{ events: EventItem[] }>("/events/mine"),
  suggestPhoto: (fields: { title: string; location: string; description: string; city: string; style: string }) =>
    request<PhotoSuggestions>("/agents/suggest-photo", { method: "POST", body: JSON.stringify(fields) }),
  uploadPhoto: (file: File) =>
    request<{ url: string }>("/uploads", { method: "POST", body: file, headers: { "Content-Type": file.type || "application/octet-stream" } }),
  getHost: (id: number | string) => request<HostProfile>(`/hosts/${encodeURIComponent(String(id))}`),
  setAvatar: (avatarUrl: string) =>
    request<{ avatar: string | null }>("/profile/avatar", { method: "PUT", body: JSON.stringify({ avatar_url: avatarUrl }) }),
  signup: (name: string, email: string, password: string) =>
    request<AuthResult>("/auth/signup", { method: "POST", body: JSON.stringify({ name, email, password }) }),
  login: (email: string, password: string) =>
    request<AuthResult>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  me: () => request<{ user: User; onboarding_completed: boolean }>("/auth/me"),
  getPreferences: () =>
    request<{ preferences: Preferences | null; onboarding_completed: boolean }>("/profile/preferences"),
  savePreferences: (preferences: Preferences) =>
    request<{ preferences: Preferences; onboarding_completed: boolean }>("/profile/preferences", {
      method: "PUT",
      body: JSON.stringify(preferences),
    }),
};

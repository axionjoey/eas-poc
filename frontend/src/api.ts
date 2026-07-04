import axios from "axios";

const api = axios.create({ baseURL: "/api" });

api.interceptors.request.use((config) => {
  const sessionId = localStorage.getItem("session_id");
  if (sessionId) config.headers["X-Session-Id"] = sessionId;
  return config;
});

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem("session_id");
      window.location.href = "/login";
    }
    return Promise.reject(err);
  }
);

// ── Auth ──────────────────────────────────────────────────────────────────────

export async function login(server_url: string, username: string, password: string) {
  const { data } = await api.post<{ session_id: string }>("/auth/login", {
    server_url,
    username,
    password,
  });
  return data;
}

export async function logout() {
  await api.delete("/auth/logout");
  localStorage.removeItem("session_id");
}

// ── Contacts ──────────────────────────────────────────────────────────────────

export interface Contact {
  id: string;
  display_name?: string;
  first_name?: string;
  last_name?: string;
  email?: string;
  phone?: string;
  company?: string;
  job_title?: string;
}

export const getContacts = () => api.get<Contact[]>("/contacts").then((r) => r.data);
export const createContact = (c: Omit<Contact, "id">) => api.post<Contact>("/contacts", c).then((r) => r.data);
export const updateContact = (id: string, c: Partial<Contact>) => api.put<Contact>(`/contacts/${encodeURIComponent(id)}`, c).then((r) => r.data);
export const deleteContact = (id: string) => api.delete(`/contacts/${encodeURIComponent(id)}`);

// ── Calendar ──────────────────────────────────────────────────────────────────

export interface CalendarEvent {
  id: string;
  subject?: string;
  start?: string;
  end?: string;
  location?: string;
  body?: string;
  all_day?: boolean;
}

export const getEvents = () => api.get<CalendarEvent[]>("/calendar").then((r) => r.data);
export const createEvent = (e: Omit<CalendarEvent, "id">) => api.post<CalendarEvent>("/calendar", e).then((r) => r.data);
export const updateEvent = (id: string, e: Partial<CalendarEvent>) => api.put<CalendarEvent>(`/calendar/${encodeURIComponent(id)}`, e).then((r) => r.data);
export const deleteEvent = (id: string) => api.delete(`/calendar/${encodeURIComponent(id)}`);

// ── Mail ──────────────────────────────────────────────────────────────────────

export interface MailFolder {
  id: string;
  name: string;
  total_count: number;
  unread_count: number;
}

export interface MailMessage {
  id: string;
  subject?: string;
  sender?: string;
  received?: string;
  is_read: boolean;
}

export interface SummaryGroup {
  group: string;
  summary: string;
}

export const getMailFolders = () => api.get<MailFolder[]>("/mail/folders").then((r) => r.data);
export const createMailFolder = (name: string) => api.post<MailFolder>("/mail/folders", { name }).then((r) => r.data);
export const getMessages = (folderId: string, limit = 100) =>
  api.get<MailMessage[]>("/mail/messages", { params: { folder_id: folderId, limit } }).then((r) => r.data);
export const moveMessages = (messageIds: string[], folderId: string) =>
  api.post("/mail/move", { message_ids: messageIds, folder_id: folderId });
export const summarize = (payload: { message_ids?: string[]; folder_id?: string; group_by?: string }) =>
  api.post<{ groups: SummaryGroup[] }>("/mail/summarize", payload).then((r) => r.data);

// ── Mail rules ────────────────────────────────────────────────────────────────

export interface Rule {
  id: string;
  field: string;
  pattern: string;
  target_folder_id: string;
  target_folder_name: string;
  enabled: boolean;
  created_at: string;
}

export interface MovedMessage {
  subject?: string;
  sender?: string;
  folder_name: string;
  by_ai: boolean;
}

export interface RuleRunResult {
  scanned: number;
  ai_moved: number;
  moved: MovedMessage[];
}

export interface MoveLogEntry {
  subject?: string;
  sender?: string;
  folder_name: string;
  moved_at: string;
  by_ai: boolean;
}

export const getRules = () => api.get<Rule[]>("/rules").then((r) => r.data);
export const createRule = (r: Omit<Rule, "id" | "created_at">) => api.post<Rule>("/rules", r).then((r2) => r2.data);
export const updateRule = (id: string, r: Omit<Rule, "id" | "created_at">) =>
  api.put<Rule>(`/rules/${encodeURIComponent(id)}`, r).then((r2) => r2.data);
export const deleteRule = (id: string) => api.delete(`/rules/${encodeURIComponent(id)}`);
export const runRules = (useAi?: boolean) =>
  api.post<RuleRunResult>("/rules/run", null, { params: useAi === undefined ? {} : { use_ai: useAi } }).then((r) => r.data);
export const getRuleLog = (limit = 50) => api.get<MoveLogEntry[]>("/rules/log", { params: { limit } }).then((r) => r.data);

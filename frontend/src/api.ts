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

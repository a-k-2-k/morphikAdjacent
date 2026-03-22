const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("morphik_token");
}

function authHeaders(): HeadersInit {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { ...authHeaders(), ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? "API error");
  }
  return res.json() as Promise<T>;
}

// Auth
export async function login(email: string, password: string) {
  const form = new URLSearchParams({ username: email, password });
  const res = await fetch(`${BASE}/auth/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: form.toString(),
  });
  if (!res.ok) throw new Error("Login failed");
  const data = await res.json();
  localStorage.setItem("morphik_token", data.access_token);
  return data;
}

export async function register(email: string, password: string) {
  return apiFetch("/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
}

// Documents
export async function listDocuments(params?: { folder_id?: string; status?: string }) {
  const qs = new URLSearchParams(params as Record<string, string>).toString();
  return apiFetch<any[]>(`/documents${qs ? "?" + qs : ""}`);
}

export async function deleteDocument(id: string) {
  const res = await fetch(`${BASE}/documents/${id}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error("Delete failed");
}

export async function uploadDocument(file: File, folderName?: string) {
  const form = new FormData();
  form.append("file", file);
  if (folderName) form.append("folder_name", folderName);
  return apiFetch<{ external_id: string; filename: string; status: string }>("/ingest", {
    method: "POST",
    body: form,
  });
}

// Search
export async function search(query: string, k = 6) {
  return apiFetch<{ query: string; results: string }>(`/search?query=${encodeURIComponent(query)}&k=${k}`);
}

// Graph
export async function graphAll() {
  return apiFetch<{ triples: any[] }>("/graph/all");
}

export async function graphQuery(entity: string, relationship_type?: string) {
  const qs = new URLSearchParams({ entity, ...(relationship_type ? { relationship_type } : {}) });
  return apiFetch<{ triples: any[] }>(`/graph/query?${qs}`);
}

// Memory
export async function saveMemory(key: string, value: string) {
  return apiFetch("/memory/save", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ key, value }),
  });
}

export async function listMemories() {
  return apiFetch<{ memories: any[] }>("/memory/list");
}

// Agent query (SSE)
export function queryAgent(query: string, onEvent: (event: any) => void): () => void {
  const ctrl = new AbortController();
  const token = getToken();

  fetch(`${BASE}/query`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ query }),
    signal: ctrl.signal,
  }).then(async (res) => {
    const reader = res.body!.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      for (const line of lines) {
        if (line.startsWith("data: ")) {
          const raw = line.slice(6).trim();
          if (raw === "[DONE]") return;
          try {
            onEvent(JSON.parse(raw));
          } catch {}
        }
      }
    }
  }).catch(() => {});

  return () => ctrl.abort();
}

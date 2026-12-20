export class ApiError extends Error {
  status: number;
  kind: string;

  constructor(status: number, kind: string, message: string) {
    super(message);
    this.status = status;
    this.kind = kind;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, { ...init, headers: { Accept: "application/json" } });
  let payload: unknown = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  if (!response.ok) {
    const body = payload as { error?: { type?: string; message?: string } } | null;
    throw new ApiError(
      response.status,
      body?.error?.type ?? "http",
      body?.error?.message ?? `request failed with HTTP ${response.status}`,
    );
  }
  return payload as T;
}

export function api<T>(path: string): Promise<T> {
  return request<T>(path);
}

export function post<T>(path: string): Promise<T> {
  return request<T>(path, { method: "POST" });
}

export function networkPath(chain: string, rest: string): string {
  return `/api/network/${encodeURIComponent(chain)}/${rest}`;
}

export function quorumPath(chain: string, call: string, value: string): string {
  const query = new URLSearchParams({ call });
  if (value) query.set("value", value);
  return networkPath(chain, `quorum?${query.toString()}`);
}

export function searchPath(chain: string, query: string): string {
  return `/api/search?${new URLSearchParams({ chain, q: query }).toString()}`;
}

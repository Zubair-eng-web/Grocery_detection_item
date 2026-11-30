export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8002";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

type Opts = RequestInit & { params?: Record<string, string | number | undefined | null>; timeoutMs?: number };

export async function api<T>(path: string, opts: Opts = {}): Promise<T> {
  const { params, timeoutMs = 30000, ...init } = opts;
  const url = new URL(path, API_BASE);
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
    }
  }
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  let res: Response;
  try {
    res = await fetch(url.toString(), { ...init, headers, cache: "no-store", signal: ctrl.signal });
  } catch (e) {
    throw new ApiError(
      (e as Error).name === "AbortError" ? "The request timed out. Please try again." : `Cannot reach the backend at ${API_BASE}. Is the FastAPI server running?`,
      0
    );
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const j = await res.json();
      if (typeof j.detail === "string") detail = j.detail;
      else if (Array.isArray(j.detail)) detail = j.detail.map((d: { msg?: string }) => d.msg ?? "Invalid input").join("; ");
      else detail = JSON.stringify(j.detail);
    } catch {}
    throw new ApiError(detail, res.status);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}
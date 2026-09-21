const API = import.meta.env.VITE_API_URL || "http://localhost:8000/api/v1";

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    headers: { "Content-Type": "application/json", ...(options?.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || `Request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export type Summary = {
  runs: { total: number; passed: number; failed: number };
  failures: number;
  environmentChecks: number;
  latestRuns: Array<{
    id: string;
    type: string;
    repository: string;
    status: string;
    environment: string;
    summary: Record<string, unknown>;
    createdAt: string;
  }>;
};

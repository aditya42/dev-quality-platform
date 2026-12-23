const API = import.meta.env.VITE_API_URL || "http://localhost:8000/api/v1";

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...auth(), ...(options?.headers || {}) },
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

let token = "";
export function useCredential(value: string) { token = value; }
function auth(): Record<string,string> {
  return token ? { Authorization: "Bearer " + token } : {};
}

export type Team = {
  owner: string; tests: string[]; passed: number; blocked: number;
  cpu: number; workerSeconds: number; usd: number; quarantine: string[];
};

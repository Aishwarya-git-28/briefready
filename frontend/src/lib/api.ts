import type { AnalyzeRequest, AnalyzeResponse } from "@/types/brief";
const BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export async function analyze(body: AnalyzeRequest): Promise<AnalyzeResponse> {
  let res: Response;
  try {
    res = await fetch(`${BASE}/api/analyze`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(60000) });
  } catch { throw new Error("Couldn't reach the analysis service. Check that the backend is running, then try again."); }
  if (!res.ok) throw new Error(`Analysis failed (error ${res.status}). Your text is still here, so try again.`);
  return res.json();
}
export async function health(): Promise<boolean> {
  try { return (await fetch(`${BASE}/health`, { signal: AbortSignal.timeout(20000) })).ok; } catch { return false; }
}

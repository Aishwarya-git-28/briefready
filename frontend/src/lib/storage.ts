import type { AnalyzeResponse, ClientQuestion, DraftBrief } from "@/types/brief";
export type Question = ClientQuestion & { include: boolean };
export interface Session { data: AnalyzeResponse; draft: DraftBrief; questions: Question[] }
const KEY = "briefready:session";
export const save = (s: Session) => { try { localStorage.setItem(KEY, JSON.stringify(s)); return true; } catch { return false; } };
export const load = (): Session | null => { try { return JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { return null; } };
export const clear = () => { try { localStorage.removeItem(KEY); } catch {} };

export type Pillar = "Deliverables" | "Timeline" | "Budget" | "Content Ownership" | "Definition of Done" | "Revision Policy";
export type Status = "Confirmed" | "Unclear" | "Missing";
export type DetectedArchetype = "Web / App" | "UI/UX Design" | "Content / Marketing" | "General";
export type ProjectType = "Auto" | DetectedArchetype;
export interface AnalyzeRequest { raw_text: string; pii_masked: boolean; project_type: ProjectType }
export interface VagueTerm { term: string; category: string; start: number; end: number; risk_reason: string }
export interface AuditItem { id: string; pillar: Pillar; label: string; status: Status; value: string; exact_quote: string | null; span_start: number | null; span_end: number | null; verification_method: "exact" | "fuzzy" | "deterministic_missing" | "rejected_hallucination"; explanation: string }
export interface BriefSection { pillar: Pillar; status: Status; content: string; source_item_ids: string[] }
export interface ChecklistItem { id: string; text: string; status: Status; checked: boolean; source_item_id: string | null }
export interface DraftBrief { project_summary: string; sections: BriefSection[]; deliverables_checklist: ChecklistItem[] }
export interface ClientQuestion { id: string; tier: "Critical Blocker" | "Kickoff Clarification"; pillar: Pillar; question: string; why_it_matters: string }
export interface VerificationStats { confirmed_count: number; unclear_count: number; missing_count: number; hallucinations_blocked: number; fuzzy_matches_recovered: number; latency_ms: number; model_used: string }
export interface AnalyzeResponse { request_id: string; original_text: string; detected_archetype: DetectedArchetype; vague_terms: VagueTerm[]; audit_items: AuditItem[]; draft_brief: DraftBrief; client_questions: ClientQuestion[]; verification_stats: VerificationStats }

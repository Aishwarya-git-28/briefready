# PROJECT SPECIFICATION: BriefReady (Team Visionary Loop — FINAL BUILD)

## 1. Mission & Non-Negotiable Rule
BriefReady is a stateless, full-stack web application that turns one pasted client project request into a verified, editable project brief, deliverables checklist, and prioritized client questions.
NON-NEGOTIABLE RULE: Never invent or extrapolate missing project details. Every "Confirmed" or "Unclear" item MUST be backed by a verbatim substring verified in Python against the input text. Missing decisions MUST be explicitly labeled "Missing" and populated as "To be confirmed".
NOTE: This is the FINAL round. Ship the complete, polished product—ZERO "coming soon" or "Round 3" placeholders anywhere in the UI.

## 2. Exact Monorepo Structure & File Ownership (DO NOT CROSS BOUNDARIES)
briefready/
├── PROJECT_SPEC.md
├── README.md                                  # Owner: Sheela K Oli
├── backend/
│   ├── requirements.txt                       # Owner: Aishwarya M
│   ├── .env.example                           # Owner: Aishwarya M
│   ├── app/
│   │   ├── __init__.py                        # Owner: Aishwarya M
│   │   ├── schemas.py                         # Owner: Aishwarya M (SHARED CONTRACT)
│   │   ├── lexicon.py                         # Owner: Dhruthi Salankimatt (Stage 1 Pre-Scan)
│   │   ├── rubrics.py                         # Owner: Dhruthi Salankimatt (Archetypes + 6-Pillar Schema)
│   │   ├── llm_client.py                      # Owner: Aishwarya M (Stage 2 Groq/Gemini JSON)
│   │   ├── verifier.py                        # Owner: Aishwarya M (Stage 3 Fuzzy-Span Grounding Gate)
│   │   ├── pipeline.py                        # Owner: Aishwarya M (Stage 1 -> 2 -> 3 Orchestrator)
│   │   └── main.py                            # Owner: Aishwarya M (FastAPI endpoints + CORS)
│   └── tests/
│       ├── benchmark_15.json                  # Owner: Dhruthi Salankimatt
│       └── test_pipeline.py                   # Owner: Dhruthi Salankimatt
├── frontend/
│   ├── package.json                           # Owner: Chandana P
│   ├── .env.example                           # Owner: Chandana P
│   └── src/
│       ├── types/brief.ts                     # Owner: Chandana P (Exact TS mirror of schemas.py)
│       ├── lib/
│       │   ├── piiRedactor.ts                 # Owner: Dhruthi Salankimatt (Email/Phone/Custom Name mask)
│       │   ├── api.ts                         # Owner: Chandana P
│       │   ├── storage.ts                     # Owner: Chandana P
│       │   └── presets.ts                     # Owner: Chandana P
│       ├── components/
│       │   ├── InputWorkspace.tsx             # Owner: Chandana P
│       │   ├── EvidencePanel.tsx              # Owner: Chandana P
│       │   ├── AuditTabs.tsx                  # Owner: Chandana P
│       │   ├── GroundingStatsBar.tsx          # Owner: Chandana P
│       │   └── CopyToolbar.tsx                # Owner: Chandana P
│       └── app/
│           ├── layout.tsx                     # Owner: Chandana P
│           ├── globals.css                    # Owner: Chandana P
│           └── page.tsx                       # Owner: Chandana P
└── docs/
    ├── USER_TESTING_LOG.md                    # Owner: Sheela K Oli
    ├── ARCHITECTURE_AND_AI_DISCLOSURE.md      # Owner: Sheela K Oli
    ├── FINAL_FORM_ANSWERS.md                  # Owner: Sheela K Oli
    └── FINAL_PDF_OUTLINE.md                   # Owner: Sheela K Oli

## 3. Exact Enums (Use These Exact Strings Everywhere)
- 6 Pillars: "Deliverables" | "Timeline" | "Budget" | "Content Ownership" | "Definition of Done" | "Revision Policy"
- Statuses: "Confirmed" | "Unclear" | "Missing"
- Project Archetypes (Input): "Auto" | "Web / App" | "UI/UX Design" | "Content / Marketing" | "General"
- Detected Archetypes (Output): "Web / App" | "UI/UX Design" | "Content / Marketing" | "General"

## 4. Shared API Contract
### GET /health
Response 200: { "status": "ok", "service": "briefready-api", "version": "2.0.0" }

### POST /api/analyze
Request JSON:
{
  "raw_text": "string (trimmed length 10..8000)",
  "pii_masked": false,
  "project_type": "Auto | Web / App | UI/UX Design | Content / Marketing | General"
}

Response 200 JSON (AnalyzeResponse):
{
  "request_id": "string (uuid)",
  "original_text": "string (exact raw_text received)",
  "detected_archetype": "Web / App | UI/UX Design | Content / Marketing | General",
  "vague_terms": [
    {
      "term": "string",
      "category": "string",
      "start": 0,
      "end": 6,
      "risk_reason": "string"
    }
  ],
  "audit_items": [
    {
      "id": "string (e.g. item_1)",
      "pillar": "Deliverables | Timeline | Budget | Content Ownership | Definition of Done | Revision Policy",
      "label": "string",
      "status": "Confirmed | Unclear | Missing",
      "value": "string (extracted fact, or 'To be confirmed' if Missing)",
      "exact_quote": "string | null (verbatim substring of original_text if Confirmed/Unclear, else null)",
      "span_start": "int | null",
      "span_end": "int | null",
      "verification_method": "exact | fuzzy | deterministic_missing | rejected_hallucination",
      "explanation": "string"
    }
  ],
  "draft_brief": {
    "project_summary": "string (strictly confirmed details only; never invent)",
    "sections": [
      {
        "pillar": "Deliverables | Timeline | Budget | Content Ownership | Definition of Done | Revision Policy",
        "status": "Confirmed | Unclear | Missing",
        "content": "string (confirmed details, or 'To be confirmed')",
        "source_item_ids": ["string"]
      }
    ],
    "deliverables_checklist": [
      {
        "id": "string (e.g. del_1)",
        "text": "string",
        "status": "Confirmed | Unclear | Missing",
        "checked": false,
        "source_item_id": "string | null"
      }
    ]
  },
  "client_questions": [
    {
      "id": "string (e.g. q_1)",
      "tier": "Critical Blocker | Kickoff Clarification",
      "pillar": "Deliverables | Timeline | Budget | Content Ownership | Definition of Done | Revision Policy",
      "question": "string",
      "why_it_matters": "string"
    }
  ],
  "verification_stats": {
    "confirmed_count": 0,
    "unclear_count": 0,
    "missing_count": 0,
    "hallucinations_blocked": 0,
    "fuzzy_matches_recovered": 0,
    "latency_ms": 0,
    "model_used": "string"
  }
}

## 5. Exact Cross-Team Function Signatures (MUST NOT CHANGE)
1. backend/app/lexicon.py (Dhruthi -> Aishwarya):
   def scan_vague_terms(text: str) -> list[dict]:
       # Returns list of dicts: term, category, start, end, risk_reason

2. backend/app/rubrics.py (Dhruthi -> Aishwarya):
   SIX_PILLARS: list[str]
   def detect_archetype(text: str) -> str:
       # Returns "Web / App" | "UI/UX Design" | "Content / Marketing" | "General"
   def enforce_six_pillars(audit_items: list[dict], vague_terms: list[dict], archetype: str = "General") -> tuple[list[dict], list[dict]]:
       # Ensures all 6 pillars exist (injecting archetype-tailored Missing/'To be confirmed' items for gaps)
       # Returns (completed_audit_items, fallback_questions)

3. frontend/src/lib/piiRedactor.ts (Dhruthi -> Chandana):
   export interface PIIMatch { type: "email" | "phone" | "custom"; original: string; placeholder: string; }
   export interface RedactionResult { redactedText: string; matches: PIIMatch[]; count: number; }
   export function redactPII(text: string, customTerms?: string[]): RedactionResult;

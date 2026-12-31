"""BriefReady Pipeline Orchestrator (Stage 1 -> Stage 2 -> Stage 3).

Coordinates:
- Archetype resolution (explicit override or Stage 1 detection)
- Stage 1: Vague-term pre-scan (`app.lexicon.scan_vague_terms`)
- Stage 2: Schema-constrained LLM extraction (`app.llm_client.extract_audit`)
- Stage 3: Grounding gate (`app.verifier.verify_and_ground`) +
           6-pillar enforcement (`app.rubrics.enforce_six_pillars`) +
           DraftBrief assembly + blocker-first client question ranking
"""

from __future__ import annotations

import re
import time
import uuid
from typing import Any

from app.llm_client import extract_audit
from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    AuditItem,
    ClientQuestion,
    DetectedArchetype,
    Pillar,
    QuestionTier,
    VagueTerm,
    VerificationStats,
)
from app.verifier import build_draft_brief, verify_and_ground

# Optional imports from Dhruthi's modules — fallback stubs activate ONLY on ImportError.
try:
    from app.lexicon import scan_vague_terms
except ImportError:
    _FALLBACK_VAGUE_PATTERNS: list[tuple[str, str, str]] = [
        (r"\basap\b", "Timeline", "No concrete target date or milestone provided."),
        (r"\bsoon\b", "Timeline", "Subjective timeframe; risks delivery mismatch."),
        (r"\bmodern\b", "Subjective Design", "Subjective aesthetic term without reference examples."),
        (r"\bclean\b", "Subjective Design", "Open to interpretation without layout/design standards."),
        (r"\bnice\b", "Subjective Design", "Subjective quality term lacking acceptance criteria."),
        (r"\bprofessional\b", "Subjective Design", "Needs concrete brand or style references."),
        (r"\bflexible\b", "Scope / Terms", "Leaves deadline, budget, or scope unanchored."),
        (r"\breasonable\b", "Budget", "No numeric budget range or cap specified."),
        (r"\baffordable\b", "Budget", "No concrete pricing constraint stated."),
        (r"\bunlimited\b", "Revision Policy", "Unbounded revisions create severe scope-creep risk."),
        (r"\bminor tweaks?\b", "Revision Policy", "Undefined count and scope of edits."),
        (r"\betc\.?\b", "Open-Ended Scope", "Implies unlisted deliverables outside confirmed scope."),
        (r"\bsomething like\b", "Open-Ended Scope", "Reference is vague; exact deliverables not enumerated."),
        (r"\btbd\b", "Unconfirmed", "Decision explicitly deferred and requires confirmation."),
        (r"\blooks good\b", "Definition of Done", "Subjective sign-off criterion instead of objective checks."),
    ]

    def scan_vague_terms(text: str) -> list[dict[str, Any]]:
        matches: list[dict[str, Any]] = []
        for pattern, category, reason in _FALLBACK_VAGUE_PATTERNS:
            for m in re.finditer(pattern, text, flags=re.IGNORECASE):
                matches.append(
                    {
                        "term": m.group(0),
                        "category": category,
                        "start": m.start(),
                        "end": m.end(),
                        "risk_reason": reason,
                    }
                )
        matches.sort(key=lambda item: (item["start"], item["end"]))
        return matches


try:
    from app.rubrics import SIX_PILLARS, detect_archetype, enforce_six_pillars
except ImportError:
    SIX_PILLARS: list[str] = [
        "Deliverables",
        "Timeline",
        "Budget",
        "Content Ownership",
        "Definition of Done",
        "Revision Policy",
    ]

    _ARCHETYPE_KEYWORDS: dict[str, tuple[str, ...]] = {
        "Web / App": (
            "website",
            "web app",
            "landing page",
            "frontend",
            "backend",
            "api",
            "shopify",
            "wordpress",
            "e-commerce",
            "ecommerce",
            "react",
            "next.js",
            "nextjs",
            "mobile app",
            "ios",
            "android",
            "dashboard",
            "portal",
            "saas",
            "checkout",
            "login",
            "auth",
            "database",
        ),
        "UI/UX Design": (
            "ui/ux",
            "ux",
            "ui ",
            "figma",
            "wireframe",
            "prototype",
            "design system",
            "mockups",
            "mockup",
            "user flow",
            "redesign",
            "logo",
            "branding",
            "brand identity",
            "typography",
            "style guide",
        ),
        "Content / Marketing": (
            "blog",
            "seo",
            "copywriting",
            "social media",
            "campaign",
            "newsletter",
            "email sequence",
            "ad copy",
            "content calendar",
            "video script",
            "instagram",
            "linkedin",
            "marketing",
            "reels",
            "article",
        ),
    }

    _ARCHETYPE_QUESTION_TEMPLATES: dict[str, dict[str, tuple[str, str, str]]] = {
        "Web / App": {
            "Deliverables": (
                "Critical Blocker",
                "Which exact pages, features, and integrations (e.g., auth, payments, CMS) are in scope?",
                "Unlisted features are the primary driver of web/app scope creep and rework.",
            ),
            "Timeline": (
                "Critical Blocker",
                "What is the target launch date and are there staging/review milestones before go-live?",
                "Development scheduling and QA buffers depend on firm launch milestones.",
            ),
            "Budget": (
                "Critical Blocker",
                "What is the approved budget or fee cap, and does it exclude hosting, domains, and paid APIs?",
                "Prevents misalignment on build scope and third-party infrastructure costs.",
            ),
            "Content Ownership": (
                "Kickoff Clarification",
                "Who will provide final copy, imagery, brand assets, and domain/hosting credentials?",
                "Missing client assets frequently block development and delay launch dates.",
            ),
            "Definition of Done": (
                "Kickoff Clarification",
                "What acceptance criteria define launch readiness (browsers, mobile responsiveness, performance, deployment)?",
                "Clear sign-off checks eliminate disputes over when the build is complete.",
            ),
            "Revision Policy": (
                "Kickoff Clarification",
                "How many rounds of design/build revisions are included before out-of-scope change requests apply?",
                "Caps iteration cycles and keeps delivery on schedule and on budget.",
            ),
        },
        "UI/UX Design": {
            "Deliverables": (
                "Critical Blocker",
                "Which exact screens, user flows, breakpoints, or design-system components need to be delivered in Figma?",
                "Screen count and fidelity level determine total design effort.",
            ),
            "Timeline": (
                "Critical Blocker",
                "When do you need wireframes, visual concepts, and final developer-ready handoff files?",
                "Design review windows must be scheduled to meet downstream build deadlines.",
            ),
            "Budget": (
                "Critical Blocker",
                "What is the approved design budget or fee range for this engagement?",
                "Aligns exploration depth and component coverage with available funds.",
            ),
            "Content Ownership": (
                "Kickoff Clarification",
                "Will you supply existing brand guidelines, logos, copy, and product screenshots?",
                "Designing with placeholder content often requires rework once real copy arrives.",
            ),
            "Definition of Done": (
                "Kickoff Clarification",
                "What counts as final sign-off (e.g., clickable prototype, annotated Figma handoff, exported assets)?",
                "Ensures design deliverables match what stakeholders and developers expect.",
            ),
            "Revision Policy": (
                "Kickoff Clarification",
                "How many rounds of feedback and revisions are included per milestone?",
                "Prevents open-ended visual exploration loops.",
            ),
        },
        "Content / Marketing": {
            "Deliverables": (
                "Critical Blocker",
                "What exact content pieces, channels, word counts, or asset formats are included?",
                "Volume and format directly govern production time and pricing.",
            ),
            "Timeline": (
                "Critical Blocker",
                "What are the draft submission, approval, and publishing dates for this campaign?",
                "Marketing launches depend on coordinated review and scheduling windows.",
            ),
            "Budget": (
                "Critical Blocker",
                "What is the content/production budget, and is paid media spend separate?",
                "Separates creative fees from advertising spend early.",
            ),
            "Content Ownership": (
                "Kickoff Clarification",
                "Who owns final usage rights, source files, and fact-checking/SME input?",
                "Clarifies publishing rights and avoids bottlenecks awaiting product input.",
            ),
            "Definition of Done": (
                "Kickoff Clarification",
                "What approval criteria or brand-voice checklist completes each deliverable (excluding unguaranteed ad metrics)?",
                "Keeps sign-off objective rather than tied to external market variance.",
            ),
            "Revision Policy": (
                "Kickoff Clarification",
                "How many editorial revision rounds are included per piece?",
                "Protects turnaround timelines across multi-asset campaigns.",
            ),
        },
        "General": {
            "Deliverables": (
                "Critical Blocker",
                "What exact outputs, formats, and quantities should be delivered?",
                "Explicit deliverables prevent mismatched expectations at handover.",
            ),
            "Timeline": (
                "Critical Blocker",
                "What is the target completion date and are there interim review dates?",
                "Establishes realistic pacing and stakeholder availability.",
            ),
            "Budget": (
                "Critical Blocker",
                "What is the budget ceiling or billing structure (fixed fee vs. hourly)?",
                "Confirms feasibility before detailed scoping begins.",
            ),
            "Content Ownership": (
                "Kickoff Clarification",
                "Who supplies source materials and who owns the final work product upon payment?",
                "Avoids delays and IP ambiguity after completion.",
            ),
            "Definition of Done": (
                "Kickoff Clarification",
                "What objective criteria confirm the project is complete and ready for sign-off?",
                "Creates a shared finish line for acceptance and final invoicing.",
            ),
            "Revision Policy": (
                "Kickoff Clarification",
                "How many rounds of revisions are included and how are extra changes priced?",
                "Manages feedback loops fairly for both sides.",
            ),
        },
    }

    def detect_archetype(text: str) -> str:
        lower = text.lower()
        scores: dict[str, int] = {}
        for arch, keywords in _ARCHETYPE_KEYWORDS.items():
            scores[arch] = sum(1 for kw in keywords if kw in lower)
        best_arch = max(scores, key=lambda k: scores[k])
        return best_arch if scores[best_arch] > 0 else "General"

    def enforce_six_pillars(
        audit_items: list[dict[str, Any]],
        vague_terms: list[dict[str, Any]],
        archetype: str = "General",
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        del vague_terms  # Reserved for domain/rubric implementations
        templates = _ARCHETYPE_QUESTION_TEMPLATES.get(
            archetype, _ARCHETYPE_QUESTION_TEMPLATES["General"]
        )
        completed: list[dict[str, Any]] = list(audit_items)
        present_pillars = {str(item.get("pillar")) for item in completed}
        fallback_questions: list[dict[str, Any]] = []
        next_idx = len(completed) + 1

        for pillar in SIX_PILLARS:
            tier, question, why = templates.get(
                pillar, _ARCHETYPE_QUESTION_TEMPLATES["General"][pillar]
            )
            pillar_items = [item for item in completed if item.get("pillar") == pillar]

            if pillar not in present_pillars:
                completed.append(
                    {
                        "id": f"item_{next_idx}",
                        "pillar": pillar,
                        "label": f"{pillar} (Unconfirmed)",
                        "status": "Missing",
                        "value": "To be confirmed",
                        "exact_quote": None,
                        "span_start": None,
                        "span_end": None,
                        "verification_method": "deterministic_missing",
                        "explanation": f"No explicit {pillar.lower()} commitment was found in the client request.",
                    }
                )
                next_idx += 1
                fallback_questions.append(
                    {
                        "tier": tier,
                        "pillar": pillar,
                        "question": question,
                        "why_it_matters": why,
                    }
                )
            elif all(item.get("status") in ("Missing", "Unclear") for item in pillar_items):
                fallback_questions.append(
                    {
                        "tier": tier,
                        "pillar": pillar,
                        "question": question,
                        "why_it_matters": why,
                    }
                )

        return completed, fallback_questions


_VALID_OUTPUT_ARCHETYPES: frozenset[str] = frozenset(
    {"Web / App", "UI/UX Design", "Content / Marketing", "General"}
)
_VALID_PILLARS: tuple[Pillar, ...] = (
    "Deliverables",
    "Timeline",
    "Budget",
    "Content Ownership",
    "Definition of Done",
    "Revision Policy",
)
_VALID_TIERS: frozenset[str] = frozenset({"Critical Blocker", "Kickoff Clarification"})
_MAX_QUESTIONS = 7


def _coerce_archetype(value: str) -> DetectedArchetype:
    if value in _VALID_OUTPUT_ARCHETYPES:
        return value  # type: ignore[return-value]
    return "General"


def _coerce_pillar(value: Any) -> Pillar:
    if isinstance(value, str):
        cleaned = value.strip().lower()
        for pillar in _VALID_PILLARS:
            if pillar.lower() == cleaned:
                return pillar
    return "Deliverables"


def _coerce_tier(value: Any, pillar: Pillar) -> QuestionTier:
    if isinstance(value, str) and value.strip() in _VALID_TIERS:
        return value.strip()  # type: ignore[return-value]
    return (
        "Critical Blocker"
        if pillar in ("Deliverables", "Timeline", "Budget")
        else "Kickoff Clarification"
    )


def _normalize_vague_terms(raw_terms: list[dict[str, Any]], text_len: int) -> list[VagueTerm]:
    normalized: list[VagueTerm] = []
    for vt in raw_terms:
        if not isinstance(vt, dict):
            continue
        start = vt.get("start")
        end = vt.get("end")
        if not isinstance(start, int) or not isinstance(end, int):
            continue
        if start < 0 or end < start or end > text_len:
            continue
        normalized.append(
            VagueTerm(
                term=str(vt.get("term", "")),
                category=str(vt.get("category", "General")),
                start=start,
                end=end,
                risk_reason=str(vt.get("risk_reason", "Ambiguous phrasing increases scope risk.")),
            )
        )
    return normalized


def _finalize_audit_items(
    raw_text: str,
    items: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    """Ensure unique IDs, canonical fields, and invariant raw_text[s:e] == exact_quote."""
    pillar_rank = {p: i for i, p in enumerate(_VALID_PILLARS)}
    finalized: list[dict[str, Any]] = []
    extra_blocked = 0

    for item in items:
        if not isinstance(item, dict):
            continue

        pillar = _coerce_pillar(item.get("pillar"))
        status = str(item.get("status") or "Missing")
        if status not in ("Confirmed", "Unclear", "Missing"):
            status = "Missing"

        quote = item.get("exact_quote")
        span_start = item.get("span_start")
        span_end = item.get("span_end")
        method = str(item.get("verification_method") or "deterministic_missing")

        if status in ("Confirmed", "Unclear"):
            valid_span = (
                isinstance(quote, str)
                and isinstance(span_start, int)
                and isinstance(span_end, int)
                and 0 <= span_start < span_end <= len(raw_text)
                and raw_text[span_start:span_end] == quote
            )
            if not valid_span:
                status = "Missing"
                quote = None
                span_start = None
                span_end = None
                method = "rejected_hallucination"
                extra_blocked += 1
        else:
            quote = None
            span_start = None
            span_end = None
            if method != "rejected_hallucination":
                method = "deterministic_missing"

        value = (
            "To be confirmed"
            if status == "Missing"
            else str(item.get("value") or quote or "To be confirmed").strip()
        )
        finalized.append(
            {
                "id": "",
                "pillar": pillar,
                "label": str(item.get("label") or f"{pillar} Details").strip(),
                "status": status,
                "value": value,
                "exact_quote": quote,
                "span_start": span_start,
                "span_end": span_end,
                "verification_method": method,
                "explanation": str(item.get("explanation") or "").strip(),
            }
        )

    finalized.sort(key=lambda x: pillar_rank.get(x["pillar"], 99))
    for idx, entry in enumerate(finalized, start=1):
        entry["id"] = f"item_{idx}"

    return finalized, extra_blocked


def _merge_and_rank_questions(
    llm_questions: list[dict[str, Any]],
    fallback_questions: list[dict[str, Any]],
    completed_items: list[dict[str, Any]],
) -> list[ClientQuestion]:
    """Merge, deduplicate, and rank client questions blocker-first (max 7)."""
    pillar_has_confirmed = {
        p: any(
            it["pillar"] == p and it["status"] == "Confirmed"
            for it in completed_items
        )
        for p in _VALID_PILLARS
    }

    combined = [q for q in llm_questions if isinstance(q, dict)] + [
        q for q in fallback_questions if isinstance(q, dict)
    ]

    deduped: list[dict[str, Any]] = []
    seen_texts: set[str] = set()
    pillar_counts: dict[str, int] = {}

    for raw_q in combined:
        q_text = str(raw_q.get("question") or "").strip()
        if not q_text:
            continue
        norm_key = re.sub(r"[^a-z0-9]+", " ", q_text.lower()).strip()
        if not norm_key or norm_key in seen_texts:
            continue

        pillar = _coerce_pillar(raw_q.get("pillar"))
        tier = _coerce_tier(raw_q.get("tier"), pillar)
        why = str(raw_q.get("why_it_matters") or "").strip() or (
            f"Clarifying {pillar.lower()} prevents scope drift and delays."
        )

        # Avoid flooding one pillar before other pillars are represented.
        if pillar_counts.get(pillar, 0) >= 2:
            continue

        seen_texts.add(norm_key)
        pillar_counts[pillar] = pillar_counts.get(pillar, 0) + 1
        deduped.append(
            {
                "tier": tier,
                "pillar": pillar,
                "question": q_text,
                "why_it_matters": why,
                "gap_priority": 0 if not pillar_has_confirmed.get(pillar, False) else 1,
            }
        )

    tier_rank = {"Critical Blocker": 0, "Kickoff Clarification": 1}
    pillar_rank = {p: i for i, p in enumerate(_VALID_PILLARS)}

    # Sort: Critical Blocker first, then unconfirmed pillars, then canonical pillar order.
    deduped.sort(
        key=lambda q: (
            tier_rank.get(q["tier"], 1),
            q["gap_priority"],
            pillar_rank.get(q["pillar"], 99),
        )
    )

    selected = deduped[:_MAX_QUESTIONS]
    return [
        ClientQuestion(
            id=f"q_{idx}",
            tier=entry["tier"],
            pillar=entry["pillar"],
            question=entry["question"],
            why_it_matters=entry["why_it_matters"],
        )
        for idx, entry in enumerate(selected, start=1)
    ]


def analyze_request(request: AnalyzeRequest) -> AnalyzeResponse:
    """Run the full 3-stage BriefReady pipeline for one stateless request."""
    start_time = time.perf_counter()
    raw_text = request.raw_text

    # Archetype resolution
    if request.project_type == "Auto":
        detected_archetype = _coerce_archetype(detect_archetype(raw_text))
    else:
        detected_archetype = _coerce_archetype(request.project_type)

    # Stage 1: Deterministic vague-term pre-scan
    raw_vague_terms = scan_vague_terms(raw_text)
    vague_terms = _normalize_vague_terms(raw_vague_terms, len(raw_text))
    vague_dicts = [vt.model_dump() for vt in vague_terms]

    # Stage 2: Schema-constrained LLM extraction (with offline fallback)
    llm_payload, model_used = extract_audit(
        raw_text=raw_text,
        vague_terms=vague_dicts,
        detected_archetype=detected_archetype,
    )

    # Stage 3a: Grounding & fuzzy-span verification gate
    verified_items, hallucinations_blocked, fuzzy_matches_recovered = verify_and_ground(
        raw_text=raw_text,
        raw_items=llm_payload.get("audit_items", []),
    )

    # Stage 3b: Enforce all 6 pillars (injecting Missing/'To be confirmed' gaps)
    completed_raw, fallback_questions = enforce_six_pillars(
        verified_items,
        vague_dicts,
        archetype=detected_archetype,
    )

    # Final invariant guard + stable IDs
    completed_items, extra_blocked = _finalize_audit_items(raw_text, completed_raw)
    total_hallucinations_blocked = hallucinations_blocked + extra_blocked

    # Stage 3c: Build DraftBrief strictly from verified Confirmed items
    draft_brief = build_draft_brief(completed_items)

    # Stage 3d: Merge & rank prioritized client questions (5-7 max)
    client_questions = _merge_and_rank_questions(
        llm_questions=llm_payload.get("client_questions", []),
        fallback_questions=fallback_questions,
        completed_items=completed_items,
    )

    confirmed_count = sum(1 for item in completed_items if item["status"] == "Confirmed")
    unclear_count = sum(1 for item in completed_items if item["status"] == "Unclear")
    missing_count = sum(1 for item in completed_items if item["status"] == "Missing")
    latency_ms = int((time.perf_counter() - start_time) * 1000)

    return AnalyzeResponse(
        request_id=str(uuid.uuid4()),
        original_text=raw_text,
        detected_archetype=detected_archetype,
        vague_terms=vague_terms,
        audit_items=[AuditItem(**item) for item in completed_items],
        draft_brief=draft_brief,
        client_questions=client_questions,
        verification_stats=VerificationStats(
            confirmed_count=confirmed_count,
            unclear_count=unclear_count,
            missing_count=missing_count,
            hallucinations_blocked=total_hallucinations_blocked,
            fuzzy_matches_recovered=fuzzy_matches_recovered,
            latency_ms=latency_ms,
            model_used=model_used,
        ),
    )

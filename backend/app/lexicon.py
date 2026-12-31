"""Stage 1 — Deterministic Pre-Scan for vague freelance project language.

Scans raw client request text against a curated regex lexicon across four
risk categories and returns exact, non-overlapping character spans.
"""

from __future__ import annotations

import re
from typing import Pattern

_CATEGORY_PRIORITY: dict[str, int] = {
    "scope_ambiguity": 0,
    "urgency": 1,
    "budget_ambiguity": 2,
    "subjective_design": 3,
}

# Each entry: (raw_regex_pattern, category, risk_reason)
_RAW_LEXICON: list[tuple[str, str, str]] = [
    # --- subjective_design ---
    (
        r"\bclean\s+and\s+modern\b",
        "subjective_design",
        "Subjective visual taste with no concrete brand guide, reference site, or layout standard.",
    ),
    (
        r"\bmodern\b",
        "subjective_design",
        "\"Modern\" is interpreted differently by every stakeholder without visual references.",
    ),
    (
        r"\bclean\b",
        "subjective_design",
        "Subjective aesthetic term that needs wireframes or reference examples to make testable.",
    ),
    (
        r"\bsleek\b",
        "subjective_design",
        "Subjective polish expectation that can drive repeated visual revision rounds.",
    ),
    (
        r"\bminimal(?:ist|istic)?\b",
        "subjective_design",
        "Minimal layout expectations vary widely without agreed section density or content limits.",
    ),
    (
        r"\bprofessional(?:\s+looking)?\b",
        "subjective_design",
        "Vague quality bar without agreed design system, typography, or acceptance criteria.",
    ),
    (
        r"\buser[- ]friendly\b",
        "subjective_design",
        "Subjective usability claim with no defined user flows, accessibility bar, or test plan.",
    ),
    (
        r"\bintuitive\b",
        "subjective_design",
        "Subjective UX expectation that cannot be verified without clear journeys and sign-off rules.",
    ),
    (
        r"\beye[- ]catching\b",
        "subjective_design",
        "Taste-based design requirement that risks unbounded creative rework.",
    ),
    (
        r"\bpremium(?:\s+(?:feel|look))?\b",
        "subjective_design",
        "Implies elevated visual polish, custom assets, or motion without defining scope or budget.",
    ),
    (
        r"\bfresh(?:\s+look)?\b",
        "subjective_design",
        "Does not specify whether existing branding stays or a full visual redesign is expected.",
    ),
    (
        r"\bmake\s+it\s+pop\b",
        "subjective_design",
        "Non-actionable visual feedback that needs concrete color, contrast, or layout direction.",
    ),
    (
        r"\bwow\s+factor\b",
        "subjective_design",
        "Unmeasurable expectation that often triggers animations or custom art outside base scope.",
    ),
    (
        r"\bengaging\b",
        "subjective_design",
        "Undefined engagement metric or interaction depth (static vs. interactive/animated).",
    ),
    (
        r"\baesthetic\b",
        "subjective_design",
        "Taste-based descriptor with no shared moodboard or design references.",
    ),
    (
        r"\btrendy\b",
        "subjective_design",
        "Subjective style direction that shifts quickly without agreed visual examples.",
    ),
    # --- urgency ---
    (
        r"\bas\s+soon\s+as\s+possible\b",
        "urgency",
        "No concrete calendar deadline, milestone schedule, or feedback SLA is defined.",
    ),
    (
        r"\basap\b",
        "urgency",
        "Signals urgency without a firm launch date, review window, or rush-fee agreement.",
    ),
    (
        r"\burgent(?:ly)?\b",
        "urgency",
        "Implies compressed delivery without defining exact date, scope trade-offs, or rush pricing.",
    ),
    (
        r"\bquick\s+turnaround\b",
        "urgency",
        "Relative speed expectation that needs an exact day/date commitment and review SLA.",
    ),
    (
        r"\bfast\s+delivery\b",
        "urgency",
        "Undefined delivery speed without agreed start date, milestones, or client approval times.",
    ),
    (
        r"\bright\s+away\b",
        "urgency",
        "Assumes immediate kickoff and capacity without confirming start date or prerequisites.",
    ),
    (
        r"\bimmediately\b",
        "urgency",
        "No agreed kickoff date, asset readiness, or realistic completion timeline.",
    ),
    (
        r"\btight\s+deadline\b",
        "urgency",
        "High schedule risk without a specific due date or prioritized MVP scope.",
    ),
    (
        r"\brush\s+job\b",
        "urgency",
        "Implies expedited work without confirming rush fees or reduced deliverable scope.",
    ),
    (
        r"\b(?:by\s+)?end\s+of\s+(?:the\s+)?week\b",
        "urgency",
        "Relative timeframe with no exact date, timezone, or feedback turnaround specified.",
    ),
    (
        r"\bquickly\b",
        "urgency",
        "Vague urgency cue without an explicit calendar deadline or milestone date.",
    ),
    (
        r"\bno\s+rush\b",
        "urgency",
        "Open-ended timeline can stall client approvals and delay project closure.",
    ),
    (
        r"\bflexible\s+timeline\b",
        "urgency",
        "Without target dates or expiry terms, scope and scheduling can drift indefinitely.",
    ),
    # --- scope_ambiguity ---
    (
        r"\bsomething\s+like\b",
        "scope_ambiguity",
        "Reference-based phrasing leaves exact features, pages, and quality parity undefined.",
    ),
    (
        r"\band\s+more\b",
        "scope_ambiguity",
        "Open-ended deliverable clause that creates an unbounded scope boundary.",
    ),
    (
        r"\band\s+so\s+on\b",
        "scope_ambiguity",
        "Implies unlisted deliverables that should be explicitly enumerated or excluded.",
    ),
    (
        r"\betc\.(?!\w)",
        "scope_ambiguity",
        "Open-ended list hides potentially major deliverables or tasks.",
    ),
    (
        r"\betc\b",
        "scope_ambiguity",
        "Open-ended list hides potentially major deliverables or tasks.",
    ),
    (
        r"\bsimple\b",
        "scope_ambiguity",
        "What feels simple to a client often omits auth, responsive states, integrations, or QA.",
    ),
    (
        r"\bbasic\b",
        "scope_ambiguity",
        "Does not specify which core features are included and which are excluded.",
    ),
    (
        r"\bstraightforward\b",
        "scope_ambiguity",
        "Assumes low complexity without confirming edge cases, integrations, or approval steps.",
    ),
    (
        r"\brough\s+idea\b",
        "scope_ambiguity",
        "Concept is not yet scoped into concrete deliverables, user flows, or acceptance criteria.",
    ),
    (
        r"\bfull\s+package\b",
        "scope_ambiguity",
        "Bundle label hides whether copywriting, hosting, SEO, maintenance, or ads are included.",
    ),
    (
        r"\ball[- ]in[- ]one\b",
        "scope_ambiguity",
        "Broad umbrella term with no itemized feature or deliverable boundary.",
    ),
    (
        r"\bstandard\s+features\b",
        "scope_ambiguity",
        "Assumes shared definition of core features without listing them explicitly.",
    ),
    (
        r"\byou\s+know\s+what\b",
        "scope_ambiguity",
        "Relies on unspoken assumptions instead of explicit, verifiable requirements.",
    ),
    (
        r"\ba\s+few\s+(?:tweaks|changes|pages|screens|posts|edits)\b",
        "scope_ambiguity",
        "\"A few\" lacks a numeric cap and invites gradual scope creep.",
    ),
    (
        r"\btweaks\b",
        "scope_ambiguity",
        "Unquantified modification request that can expand into unpaid redesign work.",
    ),
    (
        r"\bsmall\s+(?:updates|changes|edits|adjustments)\b",
        "scope_ambiguity",
        "Minimizes effort without defining exact items, locations, or revision caps.",
    ),
    (
        r"\bmaybe\b",
        "scope_ambiguity",
        "Conditional requirement — confirm whether it is in scope, Phase 2, or excluded.",
    ),
    (
        r"\bpossibly\b",
        "scope_ambiguity",
        "Uncommitted requirement that needs a clear in-scope or out-of-scope decision.",
    ),
    (
        r"\btbd\b",
        "scope_ambiguity",
        "Explicitly undecided item that blocks accurate estimation and kickoff.",
    ),
    (
        r"\bstuff\s+like\s+that\b",
        "scope_ambiguity",
        "Open-ended catch-all that leaves key deliverables unspecified.",
    ),
    (
        r"\bjust\s+(?:a|an|some)\b",
        "scope_ambiguity",
        "Minimizing phrasing often masks complex implementation, assets, or QA needs.",
    ),
    # --- budget_ambiguity ---
    (
        r"\bnot\s+too\s+expensive\b",
        "budget_ambiguity",
        "No numeric budget range or ceiling provided to align scope with pricing.",
    ),
    (
        r"\bballpark(?:\s+(?:figure|budget|estimate|price))?\b",
        "budget_ambiguity",
        "Informal estimate phrasing without an approved budget band or currency.",
    ),
    (
        r"\breasonable(?:\s+(?:price|budget|rate|cost))?\b",
        "budget_ambiguity",
        "\"Reasonable\" is subjective without a concrete range, currency, or payment structure.",
    ),
    (
        r"\bopen\s+to\s+(?:quotes|offers|suggestions|pricing)\b",
        "budget_ambiguity",
        "No target budget range disclosed, risking large misalignment on scope vs. quote.",
    ),
    (
        r"\bdepends\s+on\s+(?:the\s+)?(?:scope|price|quote|cost)\b",
        "budget_ambiguity",
        "Circular dependency between budget and scope with no baseline ceiling defined.",
    ),
    (
        r"\bbudget[- ]friendly\b",
        "budget_ambiguity",
        "Signals cost sensitivity without naming a concrete maximum budget.",
    ),
    (
        r"\blow\s+budget\b",
        "budget_ambiguity",
        "Cost constraint is unquantified; scope must be trimmed to match an exact cap.",
    ),
    (
        r"\bcompetitive\s+(?:rate|price|pricing)\b",
        "budget_ambiguity",
        "Vague pricing benchmark with no numeric range or payment milestone terms.",
    ),
    (
        r"\baffordable\b",
        "budget_ambiguity",
        "Subjective price expectation with no concrete currency amount or ceiling.",
    ),
    (
        r"\bcheap(?:ly)?\b",
        "budget_ambiguity",
        "Signals tight budget without specifying maximum spend or scope compromises.",
    ),
    (
        r"\bstandard\s+rate\b",
        "budget_ambiguity",
        "Does not specify currency, fixed-price vs. hourly terms, or total budget cap.",
    ),
]

_COMPILED_LEXICON: list[tuple[Pattern[str], str, str]] = [
    (re.compile(pattern, re.IGNORECASE), category, reason)
    for pattern, category, reason in _RAW_LEXICON
]


def scan_vague_terms(text: str) -> list[dict]:
    """Scan ``text`` for vague freelance terms and return exact non-overlapping spans.

    Each returned dictionary contains exactly these keys:
    ``term``, ``category``, ``start``, ``end``, ``risk_reason``.
    """
    if not isinstance(text, str) or not text:
        return []

    candidates: list[dict] = []
    for compiled, category, risk_reason in _COMPILED_LEXICON:
        for match in compiled.finditer(text):
            start, end = match.span()
            if start == end:
                continue
            candidates.append(
                {
                    "term": text[start:end],
                    "category": category,
                    "start": start,
                    "end": end,
                    "risk_reason": risk_reason,
                }
            )

    if not candidates:
        return []

    # Prefer longer spans first, then earlier start, then higher-priority category.
    candidates.sort(
        key=lambda item: (
            -(item["end"] - item["start"]),
            item["start"],
            _CATEGORY_PRIORITY.get(item["category"], 99),
        )
    )

    accepted: list[dict] = []
    for candidate in candidates:
        c_start = candidate["start"]
        c_end = candidate["end"]
        overlaps = any(
            c_start < existing["end"] and c_end > existing["start"]
            for existing in accepted
        )
        if not overlaps:
            accepted.append(candidate)

    accepted.sort(key=lambda item: (item["start"], item["end"]))
    return accepted

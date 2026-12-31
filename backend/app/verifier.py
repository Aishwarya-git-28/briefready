"""Stage 3: Hardened Fuzzy-Span Grounding Gate & DraftBrief Builder.

Guarantees the non-negotiable BriefReady rule:
- Every "Confirmed" or "Unclear" item MUST carry a verbatim substring
  `exact_quote` matching `raw_text[span_start:span_end]`.
- Handles messy copy-pastes (WhatsApp timestamps, line breaks, curly quotes,
  irregular dashes, extra spaces, trailing punctuation).
- Blocks fabricated/hallucinated claims and prevents numeric drift in fuzzy matches.
"""

from __future__ import annotations

import re
from typing import Any

from rapidfuzz import fuzz

from app.schemas import (
    BriefSection,
    DeliverableItem,
    DraftBrief,
    Pillar,
)

SIX_PILLARS_ORDER: tuple[Pillar, ...] = (
    "Deliverables",
    "Timeline",
    "Budget",
    "Content Ownership",
    "Definition of Done",
    "Revision Policy",
)

_CHAR_TRANSLATION: dict[int, str] = {
    ord("\u201c"): '"',
    ord("\u201d"): '"',
    ord("\u201e"): '"',
    ord("\u201f"): '"',
    ord("\u2018"): "'",
    ord("\u2019"): "'",
    ord("\u201a"): "'",
    ord("\u201b"): "'",
    ord("\u2013"): "-",
    ord("\u2014"): "-",
    ord("\u2212"): "-",
    ord("\u2010"): "-",
    ord("\u2011"): "-",
    ord("\u00a0"): " ",
}

_ZERO_WIDTH_CHARS = frozenset("\u200b\u200c\u200d\ufeff")
_EDGE_PUNCT_STRIP = " \t\r\n\"'`“”‘’.,;:!?…"
_FUZZY_SCORE_THRESHOLD = 88.0


def _build_normalized_map(text: str) -> tuple[str, list[int], list[int]]:
    """Normalize text while tracking original (start, end) char indices.

    Normalizations applied:
    - Curly quotes -> straight quotes
    - Unicode dashes -> ASCII hyphen
    - Zero-width chars removed
    - Runs of whitespace/newlines collapsed to a single space
    - Lowercased for case-insensitive matching
    """
    norm_chars: list[str] = []
    orig_starts: list[int] = []
    orig_ends: list[int] = []
    prev_was_space = True  # Avoid leading space

    for idx, ch in enumerate(text):
        if ch in _ZERO_WIDTH_CHARS:
            continue

        mapped = _CHAR_TRANSLATION.get(ord(ch), ch)
        if mapped.isspace():
            if not prev_was_space:
                norm_chars.append(" ")
                orig_starts.append(idx)
                orig_ends.append(idx + 1)
                prev_was_space = True
            elif orig_ends:
                orig_ends[-1] = idx + 1
            continue

        lower_mapped = mapped.lower()
        for sub_ch in lower_mapped:
            norm_chars.append(sub_ch)
            orig_starts.append(idx)
            orig_ends.append(idx + 1)
        prev_was_space = False

    if norm_chars and norm_chars[-1] == " ":
        norm_chars.pop()
        orig_starts.pop()
        orig_ends.pop()

    return "".join(norm_chars), orig_starts, orig_ends


def _normalize_query(query: str) -> str:
    """Apply the same normalization rules to a candidate quote."""
    norm, _, _ = _build_normalized_map(query)
    return norm


def _find_exact_span(raw_text: str, quote: str) -> tuple[int, int] | None:
    """Find case-sensitive first, then case-insensitive exact substring span."""
    if not quote:
        return None

    direct_idx = raw_text.find(quote)
    if direct_idx != -1:
        return direct_idx, direct_idx + len(quote)

    # Use regex IGNORECASE so returned indices always align with raw_text.
    match = re.search(re.escape(quote), raw_text, flags=re.IGNORECASE)
    if match:
        return match.start(), match.end()

    return None


def _snap_and_trim_span(raw_text: str, start: int, end: int) -> tuple[int, int]:
    """Trim outer whitespace and snap partial edge cuts to word boundaries."""
    length = len(raw_text)
    start = max(0, min(start, length))
    end = max(start, min(end, length))

    while start < end and raw_text[start].isspace():
        start += 1
    while end > start and raw_text[end - 1].isspace():
        end -= 1

    # Expand left if cut in the middle of an alphanumeric word.
    if 0 < start < length and raw_text[start].isalnum() and raw_text[start - 1].isalnum():
        probe = start
        while probe > 0 and raw_text[probe - 1].isalnum():
            probe -= 1
        if start - probe <= 15:
            start = probe

    # Expand right if cut in the middle of an alphanumeric word.
    if 0 < end < length and raw_text[end - 1].isalnum() and raw_text[end].isalnum():
        probe = end
        while probe < length and raw_text[probe].isalnum():
            probe += 1
        if probe - end <= 15:
            end = probe

    while start < end and raw_text[start].isspace():
        start += 1
    while end > start and raw_text[end - 1].isspace():
        end -= 1

    return start, end


def _numeric_tokens(text: str) -> list[str]:
    """Extract normalized numeric tokens (stripping thousand separators)."""
    return [tok.replace(",", "") for tok in re.findall(r"\d+(?:,\d+)*(?:\.\d+)?", text)]


def _numbers_consistent(query_norm: str, matched_slice: str) -> bool:
    """Prevent fuzzy recovery from accepting conflicting numbers or prices."""
    q_nums = _numeric_tokens(query_norm)
    if not q_nums:
        return True
    s_nums = set(_numeric_tokens(matched_slice))
    return all(num in s_nums for num in q_nums)


def _find_fuzzy_span(
    raw_text: str,
    quote: str,
    norm_text: str,
    orig_starts: list[int],
    orig_ends: list[int],
) -> tuple[int, int] | None:
    """Recover a span via normalized substring match or RapidFuzz alignment."""
    norm_query = _normalize_query(quote)
    if len(norm_query) < 4 or not norm_text:
        return None

    # 1) Direct normalized match (handles curly quotes, dashes, newlines, spaces).
    candidates = [norm_query]
    stripped_query = norm_query.strip(_EDGE_PUNCT_STRIP)
    if len(stripped_query) >= 4 and stripped_query != norm_query:
        candidates.append(stripped_query)

    for candidate in candidates:
        pos = norm_text.find(candidate)
        if pos != -1:
            end_pos = pos + len(candidate) - 1
            raw_start = orig_starts[pos]
            raw_end = orig_ends[end_pos]
            raw_start, raw_end = _snap_and_trim_span(raw_text, raw_start, raw_end)
            if raw_start < raw_end:
                return raw_start, raw_end

    # 2) Fuzzy alignment fallback (handles WhatsApp timestamps / minor edits).
    query_for_fuzzy = stripped_query if len(stripped_query) >= 4 else norm_query
    alignment = fuzz.partial_ratio_alignment(
        query_for_fuzzy,
        norm_text,
        score_cutoff=_FUZZY_SCORE_THRESHOLD,
    )
    if alignment is None:
        return None

    dest_start = alignment.dest_start
    dest_end = alignment.dest_end
    if dest_end <= dest_start or dest_end > len(orig_ends):
        return None

    # Trim any leading/trailing spaces in normalized coordinates before mapping back.
    while dest_start < dest_end and norm_text[dest_start] == " ":
        dest_start += 1
    while dest_end > dest_start and norm_text[dest_end - 1] == " ":
        dest_end -= 1
    if dest_end <= dest_start:
        return None

    raw_start = orig_starts[dest_start]
    raw_end = orig_ends[dest_end - 1]
    raw_start, raw_end = _snap_and_trim_span(raw_text, raw_start, raw_end)
    if raw_start >= raw_end:
        return None

    candidate_slice = raw_text[raw_start:raw_end]
    if not _numbers_consistent(query_for_fuzzy, candidate_slice):
        return None

    return raw_start, raw_end


def _normalize_pillar(raw_pillar: Any) -> Pillar:
    """Coerce pillar string to one of the 6 canonical pillars."""
    if isinstance(raw_pillar, str):
        cleaned = raw_pillar.strip().lower()
        for pillar in SIX_PILLARS_ORDER:
            if pillar.lower() == cleaned:
                return pillar
    return "Deliverables"


def _normalize_status(raw_status: Any) -> str:
    """Coerce status string to one of Confirmed | Unclear | Missing."""
    if isinstance(raw_status, str):
        cleaned = raw_status.strip().lower()
        if cleaned == "confirmed":
            return "Confirmed"
        if cleaned == "unclear":
            return "Unclear"
    return "Missing"


def verify_and_ground(
    raw_text: str,
    raw_items: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int, int]:
    """Verify every extracted audit item against raw_text.

    Returns:
        (verified_items, hallucinations_blocked, fuzzy_matches_recovered)
    """
    norm_text, orig_starts, orig_ends = _build_normalized_map(raw_text)

    verified_items: list[dict[str, Any]] = []
    hallucinations_blocked = 0
    fuzzy_matches_recovered = 0
    seen_rejected_keys: set[tuple[str, str]] = set()

    for idx, raw_item in enumerate(raw_items, start=1):
        if not isinstance(raw_item, dict):
            continue

        item_id = str(raw_item.get("id") or f"item_{idx}")
        pillar = _normalize_pillar(raw_item.get("pillar"))
        label = str(raw_item.get("label") or f"{pillar} Details").strip()
        status = _normalize_status(raw_item.get("status"))
        value = str(raw_item.get("value") or "").strip()
        explanation = str(raw_item.get("explanation") or "").strip()
        candidate_quote = raw_item.get("exact_quote")

        if status == "Missing":
            verified_items.append(
                {
                    "id": item_id,
                    "pillar": pillar,
                    "label": label,
                    "status": "Missing",
                    "value": "To be confirmed",
                    "exact_quote": None,
                    "span_start": None,
                    "span_end": None,
                    "verification_method": "deterministic_missing",
                    "explanation": explanation
                    or f"Not specified in the client request; {pillar.lower()} must be confirmed.",
                }
            )
            continue

        quote_str = candidate_quote.strip() if isinstance(candidate_quote, str) else ""

        # Step A: Exact substring match (case-sensitive, then case-insensitive).
        exact_span = _find_exact_span(raw_text, quote_str)
        if exact_span is not None:
            start, end = exact_span
            verified_items.append(
                {
                    "id": item_id,
                    "pillar": pillar,
                    "label": label,
                    "status": status,
                    "value": value or raw_text[start:end],
                    "exact_quote": raw_text[start:end],
                    "span_start": start,
                    "span_end": end,
                    "verification_method": "exact",
                    "explanation": explanation
                    or f"Verified verbatim match in source text for {pillar.lower()}.",
                }
            )
            continue

        # Step B: Normalized / fuzzy-span recovery.
        fuzzy_span = _find_fuzzy_span(
            raw_text,
            quote_str,
            norm_text,
            orig_starts,
            orig_ends,
        )
        if fuzzy_span is not None:
            start, end = fuzzy_span
            fuzzy_matches_recovered += 1
            verified_items.append(
                {
                    "id": item_id,
                    "pillar": pillar,
                    "label": label,
                    "status": status,
                    "value": value or raw_text[start:end],
                    "exact_quote": raw_text[start:end],
                    "span_start": start,
                    "span_end": end,
                    "verification_method": "fuzzy",
                    "explanation": explanation
                    or f"Recovered via normalized/fuzzy alignment and pinned to exact source slice for {pillar.lower()}.",
                }
            )
            continue

        # Step C: Unverified claim -> block hallucination.
        hallucinations_blocked += 1
        dedupe_key = (pillar, quote_str.lower())
        if dedupe_key in seen_rejected_keys:
            continue
        seen_rejected_keys.add(dedupe_key)

        verified_items.append(
            {
                "id": item_id,
                "pillar": pillar,
                "label": label,
                "status": "Missing",
                "value": "To be confirmed",
                "exact_quote": None,
                "span_start": None,
                "span_end": None,
                "verification_method": "rejected_hallucination",
                "explanation": (
                    "Blocked unverified claim: proposed quote could not be matched verbatim in the input text."
                ),
            }
        )

    return verified_items, hallucinations_blocked, fuzzy_matches_recovered


def build_draft_brief(verified_items: list[dict[str, Any]]) -> DraftBrief:
    """Build DraftBrief strictly from verified Confirmed items.

    Any pillar without Confirmed content MUST read "To be confirmed".
    """
    sections: list[BriefSection] = []
    confirmed_summary_parts: list[str] = []
    deliverables_checklist: list[DeliverableItem] = []

    for pillar in SIX_PILLARS_ORDER:
        pillar_items = [item for item in verified_items if item.get("pillar") == pillar]
        confirmed_items = [
            item
            for item in pillar_items
            if item.get("status") == "Confirmed" and item.get("exact_quote") is not None
        ]
        unclear_items = [
            item
            for item in pillar_items
            if item.get("status") == "Unclear" and item.get("exact_quote") is not None
        ]

        if confirmed_items:
            unique_values: list[str] = []
            for item in confirmed_items:
                val = str(item.get("value") or "").strip()
                if val and val.lower() != "to be confirmed" and val not in unique_values:
                    unique_values.append(val)
            content = "; ".join(unique_values) if unique_values else "To be confirmed"
            section_status = "Confirmed" if content != "To be confirmed" else "Missing"
            source_ids = [str(item["id"]) for item in confirmed_items]
            if section_status == "Confirmed":
                confirmed_summary_parts.append(f"{pillar}: {content}")
        elif unclear_items:
            section_status = "Unclear"
            content = "To be confirmed"
            source_ids = [str(item["id"]) for item in unclear_items]
        else:
            section_status = "Missing"
            content = "To be confirmed"
            source_ids = [str(item["id"]) for item in pillar_items]

        sections.append(
            BriefSection(
                pillar=pillar,
                status=section_status,
                content=content,
                source_item_ids=source_ids,
            )
        )

    deliverable_items = [
        item for item in verified_items if item.get("pillar") == "Deliverables"
    ]
    for del_idx, item in enumerate(deliverable_items, start=1):
        status = item.get("status", "Missing")
        text = (
            str(item.get("value") or "To be confirmed")
            if status in ("Confirmed", "Unclear") and item.get("exact_quote") is not None
            else "To be confirmed"
        )
        deliverables_checklist.append(
            DeliverableItem(
                id=f"del_{del_idx}",
                text=text,
                status=status,
                checked=False,
                source_item_id=str(item.get("id")) if item.get("id") else None,
            )
        )

    if confirmed_summary_parts:
        project_summary = "Confirmed details only — " + " | ".join(confirmed_summary_parts) + "."
    else:
        project_summary = (
            "No project details are confirmed yet. All scope decisions are to be confirmed."
        )

    return DraftBrief(
        project_summary=project_summary,
        sections=sections,
        deliverables_checklist=deliverables_checklist,
    )

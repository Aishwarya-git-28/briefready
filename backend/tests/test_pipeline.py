"""Adversarial QA test suite for BriefReady Stage 1, 6-pillar rubrics, and pipeline.

Runs cleanly both standalone (testing Dhruthi's modules and benchmark_15.json)
and post-merge with Aishwarya's verifier.py and pipeline.py.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

# Ensure `backend/` is importable regardless of pytest working directory.
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.lexicon import scan_vague_terms  # noqa: E402
from app.rubrics import SIX_PILLARS, detect_archetype, enforce_six_pillars  # noqa: E402

BENCHMARK_PATH = Path(__file__).resolve().parent / "benchmark_15.json"

VALID_CATEGORIES = {
    "subjective_design",
    "urgency",
    "scope_ambiguity",
    "budget_ambiguity",
}
VALID_ARCHETYPES = {"Web / App", "UI/UX Design", "Content / Marketing", "General"}
VALID_TIERS = {"Critical Blocker", "Kickoff Clarification"}
EXPECTED_VAGUE_KEYS = {"term", "category", "start", "end", "risk_reason"}


@pytest.fixture(scope="module")
def benchmark_cases() -> list[dict]:
    with BENCHMARK_PATH.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    assert isinstance(data, list)
    return data


# ---------------------------------------------------------------------------
# 1. Benchmark integrity
# ---------------------------------------------------------------------------


def test_benchmark_has_15_diverse_cases(benchmark_cases: list[dict]) -> None:
    assert len(benchmark_cases) == 15

    ids = [case["id"] for case in benchmark_cases]
    assert len(ids) == len(set(ids)), "Duplicate benchmark IDs found"

    archetypes = {case["expected_archetype"] for case in benchmark_cases}
    assert archetypes == VALID_ARCHETYPES

    scenario_types = {case["scenario_type"] for case in benchmark_cases}
    assert scenario_types == {
        "vague_one_liner",
        "messy_whatsapp",
        "complete_6_pillar",
        "adversarial_hallucination",
    }

    assert any(case["contains_pii"] for case in benchmark_cases)


# ---------------------------------------------------------------------------
# 2. Stage 1 — scan_vague_terms()
# ---------------------------------------------------------------------------


def test_scan_vague_terms_empty_and_clean_inputs() -> None:
    assert scan_vague_terms("") == []
    assert scan_vague_terms("   ") == []
    assert scan_vague_terms(None) == []  # type: ignore[arg-type]


def test_scan_vague_terms_exact_slices_across_benchmark(benchmark_cases: list[dict]) -> None:
    for case in benchmark_cases:
        raw_text = case["raw_text"]
        results = scan_vague_terms(raw_text)

        prev_end = -1
        for item in results:
            assert set(item.keys()) == EXPECTED_VAGUE_KEYS, f"Bad keys in {case['id']}"
            assert item["category"] in VALID_CATEGORIES, f"Bad category in {case['id']}"
            assert isinstance(item["start"], int) and isinstance(item["end"], int)
            assert 0 <= item["start"] < item["end"] <= len(raw_text)
            assert raw_text[item["start"] : item["end"]] == item["term"], (
                f"Slice mismatch in {case['id']}: "
                f"{raw_text[item['start']:item['end']]!r} != {item['term']!r}"
            )
            assert item["start"] >= prev_end, f"Overlap or unsorted span in {case['id']}"
            assert isinstance(item["risk_reason"], str) and item["risk_reason"].strip()
            prev_end = item["end"]

        found_terms_lower = {item["term"].lower() for item in results}
        for must_flag in case["must_flag_terms"]:
            assert must_flag.lower() in found_terms_lower, (
                f"Expected vague term {must_flag!r} not flagged in {case['id']}; "
                f"got {sorted(found_terms_lower)}"
            )

        found_categories = {item["category"] for item in results}
        for expected_cat in case["expected_vague_categories"]:
            assert expected_cat in found_categories, (
                f"Expected category {expected_cat!r} not found in {case['id']}; "
                f"got {sorted(found_categories)}"
            )


def test_scan_vague_terms_deduplicates_nested_phrases() -> None:
    text = "We want a clean and modern landing page as soon as possible."
    results = scan_vague_terms(text)
    terms = [r["term"].lower() for r in results]

    assert "clean and modern" in terms
    assert "modern" not in terms
    assert "clean" not in terms
    assert "as soon as possible" in terms


# ---------------------------------------------------------------------------
# 3. Archetype detection — detect_archetype()
# ---------------------------------------------------------------------------


def test_detect_archetype_across_benchmark(benchmark_cases: list[dict]) -> None:
    for case in benchmark_cases:
        detected = detect_archetype(case["raw_text"])
        assert detected == case["expected_archetype"], (
            f"Archetype mismatch for {case['id']}: "
            f"expected {case['expected_archetype']!r}, got {detected!r}"
        )


def test_detect_archetype_edge_cases_and_substring_traps() -> None:
    assert detect_archetype("") == "General"
    assert detect_archetype("   ") == "General"
    # "happy" / "approach" contain "app"; "build" / "quick" / "suite" contain "ui".
    assert detect_archetype("Happy to discuss a quick approach to build a suite of SOPs.") == "General"


# ---------------------------------------------------------------------------
# 4. 6-Pillar completeness — enforce_six_pillars()
# ---------------------------------------------------------------------------


def test_enforce_six_pillars_empty_audit_items_all_archetypes() -> None:
    questions_by_archetype: dict[str, dict[str, str]] = {}

    for archetype in ("Web / App", "UI/UX Design", "Content / Marketing", "General"):
        items, questions = enforce_six_pillars([], [], archetype=archetype)

        assert [item["pillar"] for item in items] == SIX_PILLARS
        assert len(questions) == 6

        for item in items:
            assert item["status"] == "Missing"
            assert item["value"] == "To be confirmed"
            assert item["exact_quote"] is None
            assert item["span_start"] is None
            assert item["span_end"] is None
            assert item["verification_method"] == "deterministic_missing"
            assert item["explanation"].strip()

        for q in questions:
            assert q["tier"] in VALID_TIERS
            assert q["pillar"] in SIX_PILLARS
            assert q["question"].strip()
            assert q["why_it_matters"].strip()

        questions_by_archetype[archetype] = {q["pillar"]: q["question"] for q in questions}

    # Verify domain-tailored differentiation across all 4 archetypes.
    for pillar in SIX_PILLARS:
        unique_wordings = {questions_by_archetype[arch][pillar] for arch in questions_by_archetype}
        assert len(unique_wordings) == 4, f"Expected 4 distinct questions for pillar {pillar!r}"


def test_enforce_six_pillars_preserves_existing_and_does_not_mutate_input() -> None:
    original_items = [
        {
            "id": "item_1",
            "pillar": "Deliverables",
            "label": "Core Build",
            "status": "Confirmed",
            "value": "5-page Next.js site",
            "exact_quote": "5-page Next.js site",
            "span_start": 10,
            "span_end": 29,
            "verification_method": "exact",
            "explanation": "Explicit deliverable count stated.",
        },
        {
            "id": "item_4",
            "pillar": "Budget",
            "label": "Project Budget",
            "status": "Confirmed",
            "value": "$5,000 fixed",
            "exact_quote": "$5,000 fixed",
            "span_start": 40,
            "span_end": 52,
            "verification_method": "exact",
            "explanation": "Explicit fixed budget stated.",
        },
    ]
    snapshot = json.dumps(original_items)
    vague_terms = scan_vague_terms("Need it ASAP with a clean design.")

    completed, fallback_questions = enforce_six_pillars(
        original_items, vague_terms, archetype="Web / App"
    )

    # Input must never be mutated.
    assert json.dumps(original_items) == snapshot
    assert len(completed) == 6
    assert len(fallback_questions) == 4

    # No duplicate pillars, and IDs must not collide.
    ids = [item["id"] for item in completed]
    assert len(ids) == len(set(ids))
    assert {item["pillar"] for item in completed} == set(SIX_PILLARS)

    # Vague term "ASAP" should be referenced in the injected Timeline item.
    timeline_item = next(item for item in completed if item["pillar"] == "Timeline")
    assert timeline_item["status"] == "Missing"
    assert "ASAP" in timeline_item["explanation"]


def test_enforce_six_pillars_unknown_archetype_falls_back_to_general() -> None:
    items_auto, q_auto = enforce_six_pillars([], [], archetype="Auto")
    items_general, q_general = enforce_six_pillars([], [], archetype="General")
    assert items_auto == items_general
    assert q_auto == q_general


# ---------------------------------------------------------------------------
# 5. Guarded post-merge tests (run automatically once Aishwarya's code merges)
# ---------------------------------------------------------------------------


def test_post_merge_verifier_blocks_hallucination() -> None:
    try:
        from app import verifier
    except ImportError:
        pytest.skip("verifier.py not present yet (owned by Aishwarya M)")

    raw_text = "We need a 3-page landing site built in Next.js."
    raw_items = [
        {
            "id": "item_1",
            "pillar": "Budget",
            "label": "Project Budget",
            "status": "Confirmed",
            "value": "$15,000",
            "exact_quote": "Budget is $15,000 and deadline is next Monday.",
            "explanation": "Hallucinated claim for QA test.",
        },
        {
            "id": "item_2",
            "pillar": "Deliverables",
            "label": "Landing Site",
            "status": "Confirmed",
            "value": "3-page landing site built in Next.js",
            "exact_quote": "3-page landing site built in Next.js",
            "explanation": "Explicit deliverable stated.",
        },
    ]

    verified, hallucinations_blocked, fuzzy_recovered = verifier.verify_and_ground(
        raw_text, raw_items
    )
    assert hallucinations_blocked == 1
    assert fuzzy_recovered == 0

    budget_item = next(item for item in verified if item["pillar"] == "Budget")
    assert budget_item["status"] == "Missing"
    assert budget_item["value"] == "To be confirmed"
    assert budget_item["exact_quote"] is None
    assert budget_item["span_start"] is None
    assert budget_item["span_end"] is None
    assert budget_item["verification_method"] == "rejected_hallucination"

    deliv_item = next(item for item in verified if item["pillar"] == "Deliverables")
    assert deliv_item["status"] == "Confirmed"
    assert deliv_item["verification_method"] == "exact"
    assert raw_text[deliv_item["span_start"] : deliv_item["span_end"]] == deliv_item["exact_quote"]


def test_post_merge_pipeline_preserves_grounding_invariants(benchmark_cases: list[dict]) -> None:
    try:
        from app import pipeline
        from app.schemas import AnalyzeRequest
    except ImportError:
        pytest.skip("pipeline.py/schemas.py not present yet (owned by Aishwarya M)")

    for case in benchmark_cases:
        request = AnalyzeRequest(
            raw_text=case["raw_text"],
            pii_masked=False,
            project_type="Auto",
        )
        response = pipeline.analyze_request(request)
        data = response.model_dump()

        assert data["original_text"] == case["raw_text"]
        assert data["detected_archetype"] == case["expected_archetype"], (
            f"Pipeline archetype mismatch for {case['id']}"
        )
        assert {item["pillar"] for item in data["audit_items"]} == set(SIX_PILLARS)
        assert {sec["pillar"] for sec in data["draft_brief"]["sections"]} == set(SIX_PILLARS)

        for item in data["audit_items"]:
            if item["status"] in {"Confirmed", "Unclear"}:
                s, e = item["span_start"], item["span_end"]
                assert item["exact_quote"] is not None
                assert isinstance(s, int) and isinstance(e, int)
                assert 0 <= s < e <= len(data["original_text"])
                assert data["original_text"][s:e] == item["exact_quote"], (
                    f"Span mismatch in {case['id']}: "
                    f"{data['original_text'][s:e]!r} != {item['exact_quote']!r}"
                )
            else:
                assert item["value"] == "To be confirmed"
                assert item["exact_quote"] is None

        # Non-confirmed DraftBrief sections must never leak unconfirmed claims.
        for sec in data["draft_brief"]["sections"]:
            if sec["status"] != "Confirmed":
                assert sec["content"] == "To be confirmed", (
                    f"Unconfirmed section leaked content in {case['id']}: {sec}"
                )

        # Questions capped at 7 with Critical Blockers before Kickoff Clarifications.
        tiers = [q["tier"] for q in data["client_questions"]]
        assert len(tiers) <= 7
        seen_kickoff = False
        for tier in tiers:
            if tier == "Kickoff Clarification":
                seen_kickoff = True
            elif seen_kickoff:
                raise AssertionError(
                    f"Critical Blocker appeared after Kickoff Clarification in {case['id']}"
                )

"""Project-archetype detection and 6-pillar completeness rubric enforcement.

Guarantees that every analyzed client brief covers all six canonical pillars.
Any pillar missing from the extracted audit items is deterministically filled
with a ``Missing`` / ``"To be confirmed"`` entry and an archetype-tailored
client clarification question.
"""

from __future__ import annotations

import copy
import re
from typing import Pattern

SIX_PILLARS: list[str] = [
    "Deliverables",
    "Timeline",
    "Budget",
    "Content Ownership",
    "Definition of Done",
    "Revision Policy",
]

VALID_ARCHETYPES: tuple[str, ...] = (
    "Web / App",
    "UI/UX Design",
    "Content / Marketing",
    "General",
)

# Deterministic keyword-weighted scoring table.
# Strong multi-word / domain-specific terms carry higher weights than generic nouns.
_RAW_ARCHETYPE_KEYWORDS: dict[str, list[tuple[str, int]]] = {
    "Web / App": [
        (r"\bnext\.?js\b", 4),
        (r"\breact(?:\s+native)?\b", 4),
        (r"\bfastapi\b", 4),
        (r"\bnode\.?js\b", 4),
        (r"\bdjango\b", 4),
        (r"\bshopify\b", 3),
        (r"\bwordpress\b", 3),
        (r"\bwebflow\b", 3),
        (r"\be-?commerce\b", 3),
        (r"\bweb\s+app(?:lication)?\b", 4),
        (r"\bmobile\s+app\b", 4),
        (r"\bios\b", 3),
        (r"\bandroid\b", 3),
        (r"\bflutter\b", 4),
        (r"\bfull[- ]stack\b", 4),
        (r"\bbackend\b", 3),
        (r"\bfrontend\b", 3),
        (r"\bdatabase\b", 3),
        (r"\bpostgres(?:ql)?\b", 4),
        (r"\bmongodb\b", 4),
        (r"\bauthentication\b", 3),
        (r"\bauth\b", 2),
        (r"\blogin\b", 2),
        (r"\bapi\s+integration\b", 4),
        (r"\bapi\b", 2),
        (r"\bpayment\s+gateway\b", 4),
        (r"\bstripe\b", 3),
        (r"\brazorpay\b", 3),
        (r"\bcheckout\b", 2),
        (r"\bdashboard\b", 2),
        (r"\bdeployment\b", 3),
        (r"\bhosting\b", 2),
        (r"\bwebsite\b", 2),
        (r"\bweb\s+site\b", 2),
        (r"\blanding\s+page\b", 2),
        (r"\bresponsive\s+site\b", 3),
        (r"\bwebapp\b", 4),
        (r"\bcms\b", 2),
        (r"\bbooking\s+system\b", 3),
    ],
    "UI/UX Design": [
        (r"\bfigma\s+prototype\b", 5),
        (r"\bdesign\s+system\b", 5),
        (r"\bui\s*/\s*ux\b", 5),
        (r"\bux\s+audit\b", 4),
        (r"\buser\s+research\b", 4),
        (r"\bwireframes?\b", 4),
        (r"\bhigh[- ]fidelity\b", 4),
        (r"\bfigma\b", 4),
        (r"\bprototyp(?:e|es|ing)\b", 3),
        (r"\bmockups?\b", 3),
        (r"\buser\s+flows?\b", 3),
        (r"\bcomponent\s+library\b", 4),
        (r"\bresponsive\s+breakpoints?\b", 4),
        (r"\bstyle\s+guide\b", 3),
        (r"\bbrand\s+guidelines?\b", 3),
        (r"\bvisual\s+identity\b", 3),
        (r"\bui\s+design\b", 4),
        (r"\bux\s+design\b", 4),
        (r"\binterface\s+design\b", 4),
        (r"\bredesign\b", 2),
        (r"\blogo\s+design\b", 3),
        (r"\bdesign\s+handoff\b", 4),
        (r"\bscreens?\b", 2),
        (r"\btypography\b", 2),
        (r"\bcolor\s+palette\b", 3),
    ],
    "Content / Marketing": [
        (r"\bseo\s+blog\b", 5),
        (r"\bcontent\s+calendar\b", 5),
        (r"\bsocial\s+media\s+calendar\b", 5),
        (r"\bemail\s+sequence\b", 4),
        (r"\bemail\s+campaign\b", 4),
        (r"\bcopywriting\b", 4),
        (r"\bblog\s+posts?\b", 4),
        (r"\barticles?\b", 3),
        (r"\bnewsletter\b", 3),
        (r"\bsocial\s+media\b", 3),
        (r"\binstagram\b", 3),
        (r"\blinkedin\b", 3),
        (r"\bcaption(?:s)?\b", 3),
        (r"\bcase\s+stud(?:y|ies)\b", 3),
        (r"\bwhite\s*paper\b", 4),
        (r"\bseo\b", 3),
        (r"\bkeyword\s+research\b", 4),
        (r"\bad\s+copy\b", 4),
        (r"\bmarketing\s+campaign\b", 4),
        (r"\bmeta\s+ads\b", 4),
        (r"\bgoogle\s+ads\b", 4),
        (r"\blanding\s+page\s+copy\b", 4),
        (r"\bproduct\s+descriptions?\b", 3),
        (r"\breels?\s+scripts?\b", 4),
        (r"\bword\s+count\b", 3),
        (r"\bbrand\s+voice\b", 3),
        (r"\bcontent\s+strategy\b", 4),
    ],
}

_COMPILED_ARCHETYPE_KEYWORDS: dict[str, list[tuple[Pattern[str], int]]] = {
    archetype: [(re.compile(pattern, re.IGNORECASE), weight) for pattern, weight in pairs]
    for archetype, pairs in _RAW_ARCHETYPE_KEYWORDS.items()
}

# Mapping from vague term categories to the pillar they most commonly jeopardize.
_VAGUE_CATEGORY_TO_PILLAR: dict[str, str] = {
    "scope_ambiguity": "Deliverables",
    "urgency": "Timeline",
    "budget_ambiguity": "Budget",
    "subjective_design": "Definition of Done",
}

# Distinct, domain-tailored rubric templates: 4 archetypes x 6 pillars = 24 entries.
_RUBRIC_TEMPLATES: dict[str, dict[str, dict[str, str]]] = {
    "Web / App": {
        "Deliverables": {
            "label": "Pages, Features & Technical Stack",
            "tier": "Critical Blocker",
            "explanation": "No concrete list of pages/screens, authentication, database, integrations, or hosting setup was stated.",
            "question": "Exactly which pages/screens, core features (e.g., auth, database, payments/APIs), and hosting setup are included in scope?",
            "why_it_matters": "Prevents unquoted backend, integration, or deployment work from creeping into the build.",
        },
        "Timeline": {
            "label": "Build Milestones & Launch Date",
            "tier": "Critical Blocker",
            "explanation": "No target kickoff date, staging milestone, or live launch deadline was confirmed.",
            "question": "What are your target dates for kickoff, staging review, and live launch—and how quickly can you review builds?",
            "why_it_matters": "Fixes scheduling expectations and links the launch date to client feedback turnaround.",
        },
        "Budget": {
            "label": "Development Budget & Third-Party Costs",
            "tier": "Critical Blocker",
            "explanation": "No development budget range, currency, or split for hosting/domains/paid APIs was provided.",
            "question": "What is your budget range (and currency) for the build, and are hosting, domain, and third-party API fees billed separately?",
            "why_it_matters": "Aligns technical architecture and scope with what you are actually able to spend.",
        },
        "Content Ownership": {
            "label": "Copy, Assets & Account Access",
            "tier": "Kickoff Clarification",
            "explanation": "It is unspecified who supplies website copy, media assets, domain/hosting credentials, and API keys.",
            "question": "Who is responsible for providing final copy, images/brand assets, domain/hosting access, and any third-party API keys?",
            "why_it_matters": "Missing client content and credentials are the #1 cause of stalled web launches.",
        },
        "Definition of Done": {
            "label": "QA Testing & Deployment Handoff",
            "tier": "Kickoff Clarification",
            "explanation": "Browser/device testing criteria and live deployment handoff requirements were not defined.",
            "question": "Which browsers/devices must pass QA, and does completion include live deployment, repository transfer, and handoff docs?",
            "why_it_matters": "Establishes an objective finish line so launch sign-off is unambiguous.",
        },
        "Revision Policy": {
            "label": "QA Bug Fixes & Change Requests",
            "tier": "Kickoff Clarification",
            "explanation": "No post-staging revision cap, bug-fix window, or out-of-scope change process was specified.",
            "question": "How many rounds of adjustments are included after staging review, and what is the post-launch bug-fix window vs. paid change requests?",
            "why_it_matters": "Separates defect fixes from new feature requests to prevent unpaid ongoing work.",
        },
    },
    "UI/UX Design": {
        "Deliverables": {
            "label": "Figma Screens, Breakpoints & Prototypes",
            "tier": "Critical Blocker",
            "explanation": "No exact count of Figma screens, responsive breakpoints, component library, or interactive prototype flows was given.",
            "question": "How many unique screens/views, responsive breakpoints (desktop/tablet/mobile), and clickable Figma prototype flows are required?",
            "why_it_matters": "Design effort scales directly with screen count, states, and breakpoint variations.",
        },
        "Timeline": {
            "label": "Wireframe & High-Fidelity Milestones",
            "tier": "Critical Blocker",
            "explanation": "No schedule for wireframes, high-fidelity review checkpoints, or final handoff date was stated.",
            "question": "When do you need wireframes, high-fidelity designs, and final dev-ready Figma files—and what is your review turnaround per round?",
            "why_it_matters": "Prevents feedback bottlenecks from compressing the final polish phase.",
        },
        "Budget": {
            "label": "Design Fee & Handoff Scope",
            "tier": "Critical Blocker",
            "explanation": "No design budget range or clarity on whether developer handoff support is included was provided.",
            "question": "What is your budget range (and currency) for the design work, and should ongoing developer handoff support be priced separately?",
            "why_it_matters": "Determines whether custom illustrations, design systems, or research fit within budget.",
        },
        "Content Ownership": {
            "label": "Brand Guidelines, Fonts & Visual Assets",
            "tier": "Kickoff Clarification",
            "explanation": "It is unclear whether brand guidelines, logos, licensed fonts, product copy, and imagery are already available.",
            "question": "Will you supply brand guidelines, logos, licensed fonts, final UI copy, and photography—or should placeholders/stock licensing be scoped?",
            "why_it_matters": "Avoids unexpected licensing costs and repeated redesigns when placeholder copy changes.",
        },
        "Definition of Done": {
            "label": "Dev-Ready Figma Specs & States",
            "tier": "Kickoff Clarification",
            "explanation": "Completion criteria for Figma organization, component states, and developer handoff specs were not defined.",
            "question": "Does final sign-off require organized Figma layers, empty/error/loading states, accessibility checks, and exported developer specs?",
            "why_it_matters": "Ensures engineering can build straight from the files without extra unquoted design passes.",
        },
        "Revision Policy": {
            "label": "Design Revision Rounds & Approval Sign-Off",
            "tier": "Kickoff Clarification",
            "explanation": "No limit on revision rounds per design stage or stakeholder consolidation rule was confirmed.",
            "question": "How many revision rounds are included at wireframe vs. high-fidelity stages, and who provides the single consolidated sign-off?",
            "why_it_matters": "Protects against contradictory feedback and endless subjective polish loops.",
        },
    },
    "Content / Marketing": {
        "Deliverables": {
            "label": "Asset Count, Format & Target Channels",
            "tier": "Critical Blocker",
            "explanation": "No exact asset count, word count, deliverable format, or distribution channels were confirmed.",
            "question": "How many pieces/assets do you need, what is the target word count or format for each, and which channels are they for?",
            "why_it_matters": "Scopes research, writing, and formatting effort accurately before kickoff.",
        },
        "Timeline": {
            "label": "Draft, Review & Publishing Schedule",
            "tier": "Critical Blocker",
            "explanation": "No delivery cadence, draft review dates, or publishing deadlines were provided.",
            "question": "What are the target dates for outlines/first drafts, feedback, and final publishing across your campaign schedule?",
            "why_it_matters": "Keeps content production aligned with launch dates and marketing calendars.",
        },
        "Budget": {
            "label": "Content Fee, Retainer & Ad Spend",
            "tier": "Critical Blocker",
            "explanation": "No fee structure (per-asset vs. retainer), budget range, or clarity on paid media/ad spend was stated.",
            "question": "What is your budget range (per asset or monthly retainer), and is paid ad spend or software/tool licensing kept separate?",
            "why_it_matters": "Clarifies total fee expectations and prevents conflating creative fees with media spend.",
        },
        "Content Ownership": {
            "label": "Source Materials, Voice Guide & Rights",
            "tier": "Kickoff Clarification",
            "explanation": "Ownership of brand voice guidelines, SME interviews, source research, and stock image rights was not specified.",
            "question": "Will you provide a brand voice guide, SME input/source docs, and approved visual/stock rights—and do full usage rights transfer on payment?",
            "why_it_matters": "Ensures accurate brand tone and avoids copyright or sourcing delays.",
        },
        "Definition of Done": {
            "label": "SEO Checklist & Final Publish Approval",
            "tier": "Kickoff Clarification",
            "explanation": "No measurable completion criteria such as SEO formatting, metadata, CMS upload, or final approval rules were defined.",
            "question": "Does completion mean Google Docs delivery only, or does it include SEO metadata, internal links, formatting, and CMS upload/scheduling?",
            "why_it_matters": "Clarifies whether publishing and optimization tasks are inside or outside scope.",
        },
        "Revision Policy": {
            "label": "Editing Rounds & Tone/SEO Sign-Off",
            "tier": "Kickoff Clarification",
            "explanation": "No cap on editing rounds or rule for SEO/tone approval after brief sign-off was specified.",
            "question": "How many editing rounds are included per asset, and how will tone or SEO direction changes after outline approval be handled?",
            "why_it_matters": "Prevents full rewrites caused by shifting brand direction late in the process.",
        },
    },
    "General": {
        "Deliverables": {
            "label": "Core Deliverables & Exclusions",
            "tier": "Critical Blocker",
            "explanation": "No itemized list of concrete deliverables, quantities, or explicit exclusions was found in the request.",
            "question": "What exact deliverables and quantities should be included in scope—and is anything explicitly out of scope?",
            "why_it_matters": "Creates a verifiable boundary so both sides share the same scope expectations.",
        },
        "Timeline": {
            "label": "Kickoff, Milestones & Deadline",
            "tier": "Critical Blocker",
            "explanation": "No concrete start date, review checkpoints, or final delivery deadline was stated.",
            "question": "What are your target kickoff date, intermediate review dates, and final delivery deadline?",
            "why_it_matters": "Ensures realistic capacity planning and accountable client review turnaround.",
        },
        "Budget": {
            "label": "Budget Range & Payment Terms",
            "tier": "Critical Blocker",
            "explanation": "No numeric budget range, currency, or payment milestone structure was provided.",
            "question": "What is your target budget range (with currency), and how would you prefer to structure payment milestones?",
            "why_it_matters": "Confirms commercial viability and helps tailor scope to your available budget.",
        },
        "Content Ownership": {
            "label": "Client Inputs, Assets & IP Ownership",
            "tier": "Kickoff Clarification",
            "explanation": "Responsibility for supplying source materials, assets, approvals, and final IP transfer terms was not clarified.",
            "question": "Which source materials, assets, or approvals will you provide, and what are the expectations for final file/IP ownership?",
            "why_it_matters": "Prevents delays from missing inputs and avoids ownership disputes at handoff.",
        },
        "Definition of Done": {
            "label": "Acceptance Criteria & Handoff Format",
            "tier": "Kickoff Clarification",
            "explanation": "No objective acceptance criteria or final delivery format were confirmed.",
            "question": "How will we verify the project is complete, and what exact file formats or handoff steps are required for sign-off?",
            "why_it_matters": "Replaces subjective judgment with a clear, agreed sign-off checklist.",
        },
        "Revision Policy": {
            "label": "Revision Rounds & Change Control",
            "tier": "Kickoff Clarification",
            "explanation": "No limit on included revision rounds or pricing rule for out-of-scope changes was stated.",
            "question": "How many revision rounds should be included, and how should any new requests outside the agreed scope be quoted?",
            "why_it_matters": "Protects the schedule and budget from open-ended, unpaid iteration.",
        },
    },
}


def detect_archetype(text: str) -> str:
    """Deterministically classify a client request into one of the four archetypes.

    Returns one of: ``"Web / App"``, ``"UI/UX Design"``, ``"Content / Marketing"``, ``"General"``.
    """
    if not isinstance(text, str) or not text.strip():
        return "General"

    scores: dict[str, int] = {}
    for archetype, patterns in _COMPILED_ARCHETYPE_KEYWORDS.items():
        score = 0
        for compiled, weight in patterns:
            if compiled.search(text):
                score += weight
        scores[archetype] = score

    ranked = sorted(scores.items(), key=lambda pair: pair[1], reverse=True)
    top_archetype, top_score = ranked[0]
    runner_up_score = ranked[1][1] if len(ranked) > 1 else 0

    # Fall back to General if signal is too weak or ambiguously tied at the top.
    if top_score < 2 or top_score == runner_up_score:
        return "General"

    return top_archetype


def _next_numeric_id(items: list[dict], prefix: str) -> int:
    """Find the next safe sequential integer suffix for IDs like ``item_3`` or ``q_2``."""
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    max_num = 0
    for item in items:
        raw_id = str(item.get("id", ""))
        match = pattern.match(raw_id)
        if match:
            max_num = max(max_num, int(match.group(1)))
    return max_num + 1


def _matching_vague_terms(vague_terms: list[dict], pillar: str) -> list[str]:
    """Return unique vague term strings from Stage 1 whose category maps to ``pillar``."""
    matched: list[str] = []
    seen: set[str] = set()
    for entry in vague_terms or []:
        category = entry.get("category", "")
        term = entry.get("term", "")
        if not term or _VAGUE_CATEGORY_TO_PILLAR.get(category) != pillar:
            continue
        lowered = term.lower()
        if lowered not in seen:
            seen.add(lowered)
            matched.append(term)
    return matched


def enforce_six_pillars(
    audit_items: list[dict],
    vague_terms: list[dict],
    archetype: str = "General",
) -> tuple[list[dict], list[dict]]:
    """Ensure every pillar in ``SIX_PILLARS`` is represented in ``audit_items``.

    Returns ``(completed_audit_items, fallback_questions)``.
    Does not mutate the caller's ``audit_items`` list or nested dictionaries.
    """
    resolved_archetype = archetype if archetype in _RUBRIC_TEMPLATES else "General"
    templates = _RUBRIC_TEMPLATES[resolved_archetype]

    completed_items: list[dict] = copy.deepcopy(list(audit_items or []))
    covered_pillars: set[str] = {
        str(item.get("pillar"))
        for item in completed_items
        if item.get("pillar") in SIX_PILLARS
    }

    next_item_num = _next_numeric_id(completed_items, "item_")
    next_q_num = 1
    fallback_questions: list[dict] = []

    for pillar in SIX_PILLARS:
        if pillar in covered_pillars:
            continue

        template = templates[pillar]
        flagged = _matching_vague_terms(vague_terms, pillar)

        explanation = template["explanation"]
        why_it_matters = template["why_it_matters"]
        if flagged:
            quoted = ", ".join(f'"{term}"' for term in flagged[:3])
            explanation = f"{explanation} Vague language flagged: {quoted}."
            why_it_matters = f"{why_it_matters} (Triggered by vague term(s): {quoted}.)"

        completed_items.append(
            {
                "id": f"item_{next_item_num}",
                "pillar": pillar,
                "label": template["label"],
                "status": "Missing",
                "value": "To be confirmed",
                "exact_quote": None,
                "span_start": None,
                "span_end": None,
                "verification_method": "deterministic_missing",
                "explanation": explanation,
            }
        )
        fallback_questions.append(
            {
                "id": f"q_{next_q_num}",
                "tier": template["tier"],
                "pillar": pillar,
                "question": template["question"],
                "why_it_matters": why_it_matters,
            }
        )
        next_item_num += 1
        next_q_num += 1

    return completed_items, fallback_questions

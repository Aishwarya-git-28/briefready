# BriefReady engineering and AI disclosure

[Contract](../PROJECT_SPEC.md) · [Ownership and setup](../README.md#team-contributions)

Technical owners are Aishwarya M (API and verification), Chandana P (web client), Dhruthi Salankimatt (rubrics, masking and QA) and Sheela K Oli (research and documentation).
This describes the final design and team-reported behavior. The checkout at 734c476 contains no implementation. The recovery procedure and accessibility checks below give acceptance criteria for reviewing the deployed build.

## Request boundary

The Vercel browser calls the stateless FastAPI service on Render. Automatic `GET /health` starts warm-up. Expected HTTP 200 body is `{"status":"ok","service":"briefready-api","version":"2.0.0"}`. A healthy service still needs a successful analysis to establish model availability.

`POST /api/analyze` accepts trimmed input lengths of 10–8,000 characters. A synthetic request with masking enabled looks like this.

```json
{"raw_text":"[NAME] needs a landing page ASAP.","pii_masked":true,"project_type":"Auto"}
```

Before transmission, `redactPII(text, customTerms)` replaces detected emails, phones and supplied terms. Its result contains redacted text, matches and a count. Send only the redacted string as raw_text with the flag and project type. Keep the original-to-placeholder mapping out of the payload. The flag alone cannot protect unmasked text.

Use the response's `original_text` (the exact submitted string) for every highlight. Replacing a long email with a short token shifts later positions. Restoring the email before highlighting would select the wrong words. Recheck offsets after emoji because Python counts Unicode code points and JavaScript string indices count UTF-16 units. Verify that the displayed slice equals the returned quote.

## 1 · Deterministic pre-scan

`lexicon.py` returns each vague term's category, start, end and risk reason. A phrase such as “ASAP” signals urgency without a calendar date. With Auto, `detect_archetype` chooses one of the four outputs below. An explicit choice supplies the rubric directly. These illustrative questions show how the same missing decision can vary by context.

| Archetype | Example Definition of Done question |
|---|---|
| Web / App | Which user flows must pass before launch? |
| UI/UX Design | Which screens and states need sign-off? |
| Content / Marketing | Who approves the final copy for each channel? |
| General | What will you check before accepting delivery? |

## 2 · Constrained model extraction

`pipeline.py` coordinates extraction through `llm_client.py`. Groq is primary. On provider failure the client automatically falls back to Google Gemini. Both paths must use the same evidence text, JSON contract and verifier. The provider proposes candidate facts and quotes. A successful response alone cannot confirm a claim. If both providers fail, treat analysis as unsuccessful and avoid presenting invented results. Retry limits, timeout settings and exact fallback triggers require source review.

## 3 · Evidence gate and coverage

1. Search the exact submitted string for the proposed quote. Record the matching span and `exact` method.
2. For formatting drift, locate a candidate on a comparison copy and map it back to the submitted string. For example, a candidate “landing page” may correspond to “landing” followed by a line break and “page”. Return the actual slice including that break as `exact_quote` with method `fuzzy`. Reject ambiguous or unsupported recovery. Similar wording alone cannot establish a budget or date.
3. Keep **Confirmed** for specific supported facts and **Unclear** for supported ambiguity. Both require verbatim evidence. Downgrade unsupported claims to **Missing** with `rejected_hallucination`, value **To be confirmed**, null quote and null span boundaries.
4. `enforce_six_pillars` fills absent decisions using `deterministic_missing` and returns fallback questions. Check **Deliverables**, **Timeline**, **Budget**, **Content Ownership**, **Definition of Done** and **Revision Policy**. A gap introduced by coverage is distinct from a rejected model claim.

`schemas.py` and `types/brief.ts` define the shared response. Trace sections via `source_item_ids` and checklist entries via `source_item_id` where available. Only confirmed details enter the summary. Questions carry a pillar, reason and either Critical Blocker or Kickoff Clarification priority. Changing Email/WhatsApp tone must preserve decisions and evidence.

Use `request_id` to correlate a run with its status counts, `hallucinations_blocked`, `fuzzy_matches_recovered`, `latency_ms` and `model_used`. These are per-request diagnostics. A verbatim quote can still be misinterpreted. User edits need fresh review.

## Privacy and accessibility review

- Masking is optional. Unmasked content can reach Render, Groq and, on fallback, Gemini. Use synthetic examples. Confirm network payloads, provider retention, browser storage, server logs and CORS origins before handling sensitive work. Stateless processing alone gives no retention guarantee.
- Verify keyboard access and visible focus for presets, masking, evidence links, tabs, checklist, tone controls and copy actions. Check that status labels remain readable without color. Test screen-reader announcements for loading, errors and copy success, and check zoom and mobile reflow. Accessibility conformance has not been audited.

## Disclosure register

| Component | Use and attribution | Evidence still needed |
|---|---|---|
| Groq API and Google Gemini API | External inference, primary and fallback respectively | Record both exact model IDs from deployment configuration and confirm with model_used on each path. Groq identifies the provider. |
| Python, FastAPI, Uvicorn, pytest | Server language, API, ASGI server and test runner | Check backend/requirements.txt and installed versions and licenses |
| TypeScript, TSX, CSS, Node.js, npm | Browser code and build tooling | Check frontend/package.json and lockfile for framework, React/Next.js versions, utilities and licenses |
| Vercel and Render | Web and API hosting | Confirm deployment URLs |
| OpenAI Codex | Assisted Sheela with Markdown drafting and consistency checks | Each teammate must confirm any additional coding assistants, models, generated assets and affected modules |
| Mermaid and Gamma.app | README diagram syntax and intended PDF authoring tool | Confirm actual PDF production tools on export |

**Rules 6 & 7 review remains open.** Reconcile this register with both dependency manifests, license notices, provider configuration, team declarations and the official rule text. No exhaustive dependency or coding-assistant inventory was supplied. Never publish secrets.

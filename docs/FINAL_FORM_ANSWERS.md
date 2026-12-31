# BriefReady · Round 2 final submission

## Team Name

Visionary Loop

## Team Leader

Aishwarya M

## Leader Email

aishwarya2871@gmail.com

## All Member Names

Aishwarya M, Chandana P, Dhruthi Salankimatt, Sheela K Oli

## The list of features you completed

```text
Paste one client request or start from a sample preset.
Validate requests of 10–8,000 trimmed characters.
Mask email addresses and phone numbers in the browser before analysis.
Add custom names and terms to the redaction list.
Detect the project type automatically or select it manually.
Apply tailored rubrics for Web / App, UI/UX Design, Content / Marketing and General.
Flag vague language and explain why it puts scope at risk.
Audit Deliverables, Timeline, Budget, Content Ownership, Definition of Done and Revision Policy.
Separate Confirmed, Unclear and Missing decisions in the audit.
Trace Confirmed and Unclear findings to highlighted verbatim quotes.
Recover source spans from messy WhatsApp and email formatting.
Reject unsupported claims and mark missing decisions To be confirmed.
Generate an editable project brief with a confirmed-only summary and linked sections.
Track deliverables with a checkable list linked to audit evidence.
Prioritize client questions as Critical Blocker or Kickoff Clarification and explain each one.
Switch client questions between Email and WhatsApp tone.
Copy results for sharing.
Display live status counts, blocked claims, recovered matches, latency and model used.
Fall back automatically from Groq to Gemini on provider failure.
Warm the API with an automatic health check.
```

## Technology and implementation details

BriefReady uses a TypeScript web client on Vercel and a stateless Python FastAPI service running under Uvicorn on Render. Optional browser-side masking replaces emails, phones and custom terms before POST /api/analyze. The UI highlights the same text the server verified, keeping evidence aligned after redaction.

First, Python flags vague language and resolves the project archetype. Second, Groq extracts structured candidates with Gemini as automatic fallback. Third, Python verifies each quote against the submitted text. Fuzzy recovery locates formatting-damaged spans and returns the actual source substring. Unsupported claims become Missing. Archetype rules fill gaps across six pillars and supply follow-up questions. The results show evidence, an editable brief, a checklist and live verification statistics.

## What changed from your original proposal, and why?

When Round 2 became the final round, we brought all three upgrades originally planned for Round 3 into this release. We hardened quote matching for messy client messages, tailored the six-pillar rubric to four project types and expanded privacy and communication controls with custom-name redaction and Email/WhatsApp tone switching. These changes help freelancers verify real-world messages and ask relevant questions in the channel they already use. We also added Groq-to-Gemini failover to keep the demo running through provider errors and live grounding statistics so judges can inspect each analysis.

## What does NOT work yet?

After idle time, the first Render free-tier request can take roughly 20–40 seconds. An automatic GET /health ping starts warm-up, but users may still wait. Regex masking can miss arbitrary proper nouns, so users must add sensitive names manually. The vague-term lexicon is English-only. Users can copy questions into a conversation, but there is no multi-turn client Q&A link. A matching quote establishes where a finding came from. Users still need to check its interpretation.

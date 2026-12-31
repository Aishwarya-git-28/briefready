# BriefReady

Turn one client message into an editable brief, a deliverables checklist and the questions to ask before quoting.

**Live Deployed URL** — [INSERT VERCEL URL] · **Final Project PDF** — [INSERT PUBLIC PDF URL] · **Status: Final Build Complete**

[Source repository](https://github.com/Aishwarya-git-28/briefready) · [Architecture and disclosure](docs/ARCHITECTURE_AND_AI_DISCLOSURE.md) · [Testing protocol](docs/USER_TESTING_LOG.md)

Round 2 is the final round. This summary reflects Team Visionary Loop’s final build report. The current checkout contains the [shared specification](PROJECT_SPEC.md) and documentation. Running the app requires the team's backend and frontend trees.

## From message to scope

Paste a 10–8,000 character request or try a preset. Mask emails, phone numbers and custom names before sending. Choose **Auto** or select **Web / App**, **UI/UX Design**, **Content / Marketing** or **General**.

For example, “Build a landing page ASAP” gives you a deliverable and a vague deadline. Select the timeline finding to inspect “ASAP”. A missing budget stays **To be confirmed**. Edit the draft, tick off deliverables and copy questions in Email or WhatsApp tone. Ask **Critical Blocker** questions before **Kickoff Clarification** questions. Each includes a reason.

## Three-stage constrained pipeline

```mermaid
flowchart TD
    A[Browser · paste and optionally mask] -->|POST /api/analyze| B[1 · Python pre-scan]
    B --> C[2 · Structured extraction]
    C --> D[Groq]
    D -->|Provider failure| E[Gemini]
    D -->|Candidate JSON| F[3 · Python evidence check]
    E -->|Candidate JSON| F
    F --> G[Six-pillar audit and questions]
    G --> H[Evidence highlights · editable brief · checklist]
    G --> I[Grounding statistics]
```

1. **Pre-scan.** Locate vague terms and explain the risk. Resolve the project type.
2. **Extract.** Request structured candidates and source quotes. If Groq fails, Gemini takes over.
3. **Verify.** Python checks each quote against the submitted text. Only **Confirmed** and **Unclear** findings with verbatim evidence survive. Unsupported claims become **Missing**. Only confirmed facts enter the summary.

Every audit covers **Deliverables**, **Timeline**, **Budget**, **Content Ownership**, **Definition of Done** and **Revision Policy**. The live statistics bar reports status counts, rejected claims, recovered spans, latency and model used.

### All three proposed improvements shipped

- **Messy copy-paste recovery** reconnects quotes to original WhatsApp or email text despite formatting differences.
- **Project-specific rubrics** tailor missing decisions and follow-up questions to four project types.
- **Expanded redaction and tone controls** add custom names to email and phone masking and let users switch between Email and WhatsApp wording.

## Windows PowerShell setup

Use Python with the Windows launcher, Node.js with npm and the complete source tree. Start both terminals in the repository root. The commands assume the spec layout and a Next.js development server. Exact environment keys and dependency versions require the build's example files. Keep provider keys on the server.

**Terminal 1 — API**

```powershell
Set-Location backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
python -m uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — web**

```powershell
Invoke-RestMethod http://localhost:8000/health
Set-Location frontend
npm.cmd install
if (!(Test-Path .env.local)) { Copy-Item .env.example .env.local }
notepad .env.local
npm run dev
```

Open http://localhost:3000 or the address printed by npm. Match these **provisional variable names** to the actual templates before running.

| File | Setting | Local value |
|---|---|---|
| backend/.env | GROQ_API_KEY | Private Groq key |
| backend/.env | GEMINI_API_KEY | Private Gemini key for failover |
| frontend/.env.local | NEXT_PUBLIC_API_BASE_URL | http://localhost:8000 |

Allow the web origin in backend CORS. For deployment use the Render HTTPS base URL and allow the Vercel origin.

**QA — separate PowerShell terminal at repository root**

```powershell
.\backend\.venv\Scripts\Activate.ps1
python -m pip install pytest
pytest backend/tests/test_pipeline.py -v
```

Check the 15 benchmark cases against the run output before reporting results.

## Team contributions

Ownership follows PROJECT_SPEC.md. Paths in braces share a directory.

| Member | Responsibility and files |
|---|---|
| Aishwarya M | Team leader, API and verification. `backend/{requirements.txt,.env.example}`, `backend/app/{__init__.py,schemas.py,llm_client.py,verifier.py,pipeline.py,main.py}` |
| Chandana P | Web app and evidence UI. `frontend/{package.json,.env.example}`, `frontend/src/types/brief.ts`, `frontend/src/lib/{api.ts,storage.ts,presets.ts}`, `frontend/src/components/{InputWorkspace.tsx,EvidencePanel.tsx,AuditTabs.tsx,GroundingStatsBar.tsx,CopyToolbar.tsx}`, `frontend/src/app/{layout.tsx,globals.css,page.tsx}` |
| Dhruthi Salankimatt | Pre-scan, rubrics, QA and masking. `backend/app/{lexicon.py,rubrics.py}`, `backend/tests/{benchmark_15.json,test_pipeline.py}`, `frontend/src/lib/piiRedactor.ts` |
| Sheela K Oli | Product research, testing and documentation. `README.md`, `docs/{USER_TESTING_LOG.md,ARCHITECTURE_AND_AI_DISCLOSURE.md,FINAL_FORM_ANSWERS.md,FINAL_PDF_OUTLINE.md}` |

## AI, APIs & open-source disclosure — Rules 6 & 7

Groq and Google Gemini provide structured extraction. Team-authored Python rules check evidence and fill gaps. The documented stack includes FastAPI, Uvicorn, TypeScript and pytest. OpenAI Codex assisted with these documents. See the [disclosure register](docs/ARCHITECTURE_AND_AI_DISCLOSURE.md#disclosure-register) for attribution and outstanding model, license and assistant checks before submission.

## Known limitations & post-hackathon roadmap

Render may take roughly 20–40 seconds to wake after idle time. An automatic GET /health ping starts warming the API. Masking can miss names unless entered manually. The vague-term lexicon covers English. Quote matching verifies text presence, so review meaning before sharing.

Next priorities are a redaction preview, multilingual lexicon tests and an opt-in client Q&A link for multiple rounds of clarification.

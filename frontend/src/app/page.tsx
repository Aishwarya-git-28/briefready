"use client";

import { useEffect, useMemo, useState } from "react";
import AuditTabs from "@/components/AuditTabs";
import CopyToolbar from "@/components/CopyToolbar";
import EvidencePanel from "@/components/EvidencePanel";
import GroundingStatsBar from "@/components/GroundingStatsBar";
import InputWorkspace from "@/components/InputWorkspace";
import { analyze, health } from "@/lib/api";
import { detectArchetypeLocal } from "@/lib/archetype";
import { redactPII } from "@/lib/piiRedactor";
import * as store from "@/lib/storage";
import type { DetectedArchetype, ProjectType } from "@/types/brief";

type EngineState = "Waking Engine..." | "Engine Ready" | "Engine Offline";

export default function Page() {
  const [text, setText] = useState("");
  const [isAutoMode, setIsAutoMode] = useState(true);
  const [manualType, setManualType] = useState<ProjectType>("Auto");
  const [mask, setMask] = useState(true);
  const [names, setNames] = useState("");
  const [session, setSession] = useState<store.Session | null>(null);
  const [saved, setSaved] = useState(true);
  const [active, setActive] = useState<{ id: string; n: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [engine, setEngine] = useState<EngineState>("Waking Engine...");

  useEffect(() => {
    setSession(store.load());
    health().then((ok) => setEngine(ok ? "Engine Ready" : "Engine Offline"));
  }, []);

  useEffect(() => {
    if (session) {
      setSaved(store.save(session));
    }
  }, [session]);

  const redaction = useMemo(
    () =>
      redactPII(
        text,
        names
          .split(",")
          .map((x) => x.trim())
          .filter(Boolean)
      ),
    [text, names]
  );

  const payloadText = mask ? redaction.redactedText : text;

  const detectedType: DetectedArchetype | null = useMemo(() => {
    if (!isAutoMode) return null;
    if (text.trim().length < 10) return null;
    if (session && session.data.original_text === payloadText) {
      return session.data.detected_archetype;
    }
    return detectArchetypeLocal(text);
  }, [isAutoMode, text, session, payloadText]);

  function handleSelectType(next: ProjectType) {
    if (next === "Auto") {
      setIsAutoMode(true);
      setManualType("Auto");
    } else {
      setIsAutoMode(false);
      setManualType(next);
    }
  }

  async function run() {
    setBusy(true);
    setError("");
    try {
      const data = await analyze({
        raw_text: payloadText,
        pii_masked: mask,
        project_type: isAutoMode ? "Auto" : manualType,
      });
      setSession({
        data,
        draft: data.draft_brief,
        questions: data.client_questions.map((q) => ({ ...q, include: true })),
      });
      setActive(null);
      setEngine("Engine Ready");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function startOver() {
    store.clear();
    setSession(null);
    setText("");
    setActive(null);
    setError("");
  }

  const engineClass =
    engine === "Engine Ready"
      ? "engine ok"
      : engine === "Engine Offline"
      ? "engine offline"
      : "engine";

  return (
    <main className="shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <svg
              width="22"
              height="22"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M9 11l3 3L22 4" />
              <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" />
            </svg>
          </div>
          <div>
            <h1>BriefReady</h1>
            <p className="brand-sub">
              Every confirmed detail traces back to the client’s own words.
            </p>
          </div>
        </div>
        <span className={engineClass} role="status">
          <span className="engine-dot" aria-hidden="true" />
          {engine}
        </span>
      </header>

      <InputWorkspace
        text={text}
        setText={setText}
        type={isAutoMode ? "Auto" : manualType}
        setType={handleSelectType}
        isAutoMode={isAutoMode}
        detectedType={detectedType}
        mask={mask}
        setMask={setMask}
        names={names}
        setNames={setNames}
        matches={redaction.matches}
        masked={redaction.count}
        busy={busy}
        onRun={run}
      />

      {error && (
        <div role="alert" className="alert-error">
          <span>{error}</span>
          <button className="chip chip-danger" onClick={() => setError("")}>
            Dismiss
          </button>
        </div>
      )}

      {session && (
        <>
          <GroundingStatsBar data={session.data} />
          <CopyToolbar s={session} />
          <div className="split">
            <EvidencePanel data={session.data} active={active} />
            <AuditTabs
              key={session.data.request_id}
              s={session}
              saved={saved}
              update={(patch) => setSession({ ...session, ...patch })}
              trace={(id) => setActive({ id, n: Date.now() })}
            />
          </div>
          <div className="row">
            <button className="chip chip-subtle" onClick={startOver}>
              Start over
            </button>
          </div>
        </>
      )}

      <footer className="footer-bar">
        <span>
          Stateless processing: client requests are never stored on our servers.
          Edits auto-save locally in your browser.
        </span>
        <span>Team Visionary Loop · BriefReady v2.0</span>
      </footer>
    </main>
  );
}

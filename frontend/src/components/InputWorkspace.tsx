import { PRESETS } from "@/lib/presets";
import type { PIIMatch } from "@/lib/piiRedactor";
import type { DetectedArchetype, ProjectType } from "@/types/brief";

const TYPES: ProjectType[] = [
  "Auto",
  "Web / App",
  "UI/UX Design",
  "Content / Marketing",
  "General",
];

interface Props {
  text: string;
  setText(v: string): void;
  type: ProjectType;
  setType(v: ProjectType): void;
  isAutoMode: boolean;
  detectedType: DetectedArchetype | null;
  mask: boolean;
  setMask(v: boolean): void;
  names: string;
  setNames(v: string): void;
  matches: PIIMatch[];
  masked: number;
  busy: boolean;
  onRun(): void;
}

export default function InputWorkspace(p: Props) {
  const n = p.text.trim().length;
  const overLimit = n > 8000;
  const tooShort = n > 0 && n < 10;

  return (
    <section className="panel">
      <div className="panel-head">
        <label htmlFor="req">
          <h2>Paste the client’s request</h2>
        </label>
        <span className="section-label">Try a preset</span>
      </div>

      <div className="row">
        {PRESETS.map((preset) => (
          <button
            key={preset.name}
            type="button"
            className="chip chip-subtle"
            onClick={() => p.setText(preset.text)}
          >
            {preset.name}
          </button>
        ))}
      </div>

      <textarea
        id="req"
        className="req-textarea"
        rows={6}
        placeholder="Drop in the email, WhatsApp thread, or Slack message — however messy."
        value={p.text}
        onChange={(e) => p.setText(e.target.value)}
      />

      <div
        className={`char-bar ${overLimit ? "over" : tooShort ? "warn" : ""}`}
      >
        <span>
          {overLimit
            ? "Over the 8,000 character limit — please shorten the message."
            : tooShort
            ? "Add a few more characters (minimum 10 required)."
            : "Only confirmed facts grounded in this text enter your draft brief."}
        </span>
        <span>{n.toLocaleString()} / 8,000</span>
      </div>

      <div className="control-box">
        <div className="spread">
          <div className="row">
            <span className="section-label">Project type</span>
            {p.isAutoMode && p.detectedType && (
              <span className="pill pill-indigo">Auto · Detected</span>
            )}
          </div>
          <div className="row" role="group" aria-label="Project type">
            {TYPES.map((t) => {
              const isSelected = p.isAutoMode
                ? p.detectedType
                  ? t === p.detectedType
                  : t === "Auto"
                : p.type === t;
              return (
                <button
                  key={t}
                  type="button"
                  className="chip"
                  aria-pressed={isSelected}
                  onClick={() => p.setType(t)}
                >
                  {t}
                </button>
              );
            })}
          </div>
        </div>

        <div className="spread">
          <label className="switch">
            <input
              type="checkbox"
              role="switch"
              checked={p.mask}
              onChange={(e) => p.setMask(e.target.checked)}
            />
            Mask PII locally before analysis
          </label>
          {p.mask && (
            <span className={`pill ${p.masked > 0 ? "pill-indigo" : ""}`}>
              {p.masked} PII {p.masked === 1 ? "item" : "items"} masked locally
            </span>
          )}
        </div>

        {p.mask && (
          <>
            <input
              type="text"
              aria-label="Custom names or companies to mask"
              placeholder="Custom names/companies to mask (comma-separated, e.g. Rahul, Acme Studio)"
              value={p.names}
              onChange={(e) => p.setNames(e.target.value)}
            />
            {p.matches.length > 0 && (
              <div className="mask-preview" aria-label="Masked PII preview">
                {p.matches.slice(0, 8).map((m, idx) => (
                  <span key={`${m.placeholder}-${idx}`} className="mask-chip">
                    {m.type}: {m.placeholder}
                  </span>
                ))}
                {p.matches.length > 8 && (
                  <span className="pill">+{p.matches.length - 8} more</span>
                )}
              </div>
            )}
          </>
        )}
      </div>

      <button
        type="button"
        className="primary"
        disabled={p.busy || n < 10 || n > 8000}
        onClick={p.onRun}
      >
        {p.busy && <span className="spinner" aria-hidden="true" />}
        {p.busy ? "Verifying request against evidence…" : "Build verified brief"}
      </button>
    </section>
  );
}

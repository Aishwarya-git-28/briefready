import { useState } from "react";
import type { Session } from "@/lib/storage";

function SegmentedToggle({
  on,
  set,
  onLabel,
  offLabel,
}: {
  on: boolean;
  set(v: boolean): void;
  onLabel: string;
  offLabel: string;
}) {
  return (
    <span className="seg">
      <button type="button" aria-pressed={on} onClick={() => set(true)}>
        {onLabel}
      </button>
      <button type="button" aria-pressed={!on} onClick={() => set(false)}>
        {offLabel}
      </button>
    </span>
  );
}

export default function CopyToolbar({ s }: { s: Session }) {
  const [md, setMd] = useState(true);
  const [mail, setMail] = useState(true);
  const [msg, setMsg] = useState("");
  const d = s.draft;

  const heading = (prefix: string, title: string) =>
    md ? `${prefix} ${title}` : title.toUpperCase();

  const buildBrief = () =>
    [
      heading("#", "Project brief"),
      d.project_summary,
      ...d.sections.map((x) => `${heading("##", x.pillar)}\n${x.content}`),
      `${heading("##", "Deliverables")}\n${d.deliverables_checklist
        .map((c) => `- ${md ? (c.checked ? "[x] " : "[ ] ") : ""}${c.text}`)
        .join("\n")}`,
    ].join("\n\n");

  const buildQuestions = () => {
    const selected = s.questions.filter((x) => x.include);
    if (!mail) {
      return `Hi! A few quick questions before we start:\n${selected
        .map((x) => `• ${x.question}`)
        .join("\n")}\nThanks!`;
    }
    let idx = 0;
    const renderTier = (tier: string, title: string) => {
      const group = selected.filter((x) => x.tier === tier);
      return group.length
        ? `${title}\n${group.map((x) => `${++idx}. ${x.question}`).join("\n")}\n\n`
        : "";
    };
    return `Subject: A few questions before we begin\n\nHello,\n\nThank you for sharing your project. Could you help us with the points below?\n\n${renderTier(
      "Critical Blocker",
      "Critical blockers"
    )}${renderTier("Kickoff Clarification", "Kickoff clarifications")}Best regards`;
  };

  const copy = async (text: string, key: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setMsg(key);
    } catch {
      setMsg("blocked");
    }
    window.setTimeout(() => setMsg(""), 2000);
  };

  const hasSelectedQuestions = s.questions.some((q) => q.include);

  return (
    <div className="toolbar">
      <div className="toolbar-group">
        <SegmentedToggle
          on={md}
          set={setMd}
          onLabel="Markdown"
          offLabel="Plain Text"
        />
        <button
          type="button"
          className={`btn-copy ${msg === "brief" ? "copied" : ""}`}
          onClick={() => copy(buildBrief(), "brief")}
        >
          {msg === "brief" ? "✓ Brief Copied" : "Copy Brief"}
        </button>
      </div>

      <div className="toolbar-group">
        <SegmentedToggle
          on={mail}
          set={setMail}
          onLabel="Polite Email"
          offLabel="WhatsApp / Slack"
        />
        <button
          type="button"
          className={`btn-copy ${msg === "q" ? "copied" : ""}`}
          disabled={!hasSelectedQuestions}
          onClick={() => copy(buildQuestions(), "q")}
        >
          {msg === "q" ? "✓ Questions Copied" : "Copy Client Questions"}
        </button>
      </div>

      {msg === "blocked" && (
        <span role="alert" className="tag Missing">
          Copy was blocked by the browser
        </span>
      )}
    </div>
  );
}

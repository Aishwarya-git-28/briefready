import { useState } from "react";
import type { ChecklistItem, DraftBrief, Status } from "@/types/brief";
import type { Question, Session } from "@/lib/storage";

export const Badge = ({ s }: { s: Status }) => (
  <span className={`tag ${s}`}>
    {s === "Confirmed"
      ? "✓ Confirmed"
      : s === "Unclear"
      ? "⚠ Unclear"
      : "? Missing · To be confirmed"}
  </span>
);

const METHOD_LABEL = {
  exact: "Exact Quote",
  fuzzy: "Fuzzy Span Recovered",
  deterministic_missing: "6-Pillar Guardrail",
  rejected_hallucination: "Unsupported Claim Blocked",
} as const;

interface Props {
  s: Session;
  update(p: Partial<Session>): void;
  trace(id: string): void;
  saved: boolean;
}

export default function AuditTabs({ s, update, trace, saved }: Props) {
  const [tab, setTab] = useState(0);
  const [filter, setFilter] = useState<Status | "All">("All");
  const [add, setAdd] = useState("");

  const d = s.draft;
  const draft = (p: Partial<DraftBrief>) => update({ draft: { ...d, ...p } });
  const list = d.deliverables_checklist;
  const updateChecklistItem = (id: string, p: Partial<ChecklistItem>) =>
    draft({
      deliverables_checklist: list.map((c) =>
        c.id === id ? { ...c, ...p } : c
      ),
    });
  const updateQuestion = (id: string, p: Partial<Question>) =>
    update({
      questions: s.questions.map((q) => (q.id === id ? { ...q, ...p } : q)),
    });

  const filteredItems = s.data.audit_items.filter(
    (i) => filter === "All" || i.status === filter
  );

  const countByStatus = (st: Status) =>
    s.data.audit_items.filter((i) => i.status === st).length;

  const tabs = [
    { label: "Scope audit", count: s.data.audit_items.length },
    { label: "Brief & checklist", count: list.length },
    { label: "Client questions", count: s.questions.length },
  ];

  return (
    <section className="panel">
      <div className="tabs" role="tablist" aria-label="Audit views">
        {tabs.map((t, i) => (
          <button
            key={t.label}
            type="button"
            role="tab"
            aria-selected={tab === i}
            onClick={() => setTab(i)}
          >
            <span>{t.label}</span>
            <span className="tab-count">{t.count}</span>
          </button>
        ))}
      </div>

      {tab === 0 && (
        <div className="group" role="tabpanel">
          <div className="row" role="group" aria-label="Filter by status">
            {(["All", "Confirmed", "Unclear", "Missing"] as const).map((f) => {
              const count =
                f === "All" ? s.data.audit_items.length : countByStatus(f);
              return (
                <button
                  key={f}
                  type="button"
                  className="chip"
                  aria-pressed={filter === f}
                  onClick={() => setFilter(f)}
                >
                  {f} ({count})
                </button>
              );
            })}
          </div>

          {filteredItems.length === 0 ? (
            <div className="empty-state">
              No items marked “{filter}” in this analysis.
            </div>
          ) : (
            filteredItems.map((item) => (
              <article key={item.id} className={`card ${item.status}`}>
                <div className="spread">
                  <div className="row">
                    <Badge s={item.status} />
                    <span
                      className={`pill ${
                        item.verification_method === "rejected_hallucination"
                          ? "pill-blocked"
                          : item.verification_method === "fuzzy"
                          ? "pill-fuzzy"
                          : ""
                      }`}
                    >
                      {METHOD_LABEL[item.verification_method]}
                    </span>
                  </div>
                  {item.span_start != null && (
                    <button
                      type="button"
                      className="chip chip-trace"
                      onClick={() => trace(item.id)}
                    >
                      Click-to-Trace
                    </button>
                  )}
                </div>
                <h3>
                  {item.pillar}: {item.label}
                </h3>
                <p className="item-value">{item.value}</p>
                {item.exact_quote && <blockquote>{item.exact_quote}</blockquote>}
                <p className="muted">{item.explanation}</p>
              </article>
            ))
          )}
        </div>
      )}

      {tab === 1 && (
        <div className="group" role="tabpanel">
          <div className="spread">
            <span className="muted" role="status">
              {saved
                ? "Auto-saved locally in your browser"
                : "Could not save draft in this browser"}
            </span>
            <button
              type="button"
              className="chip chip-subtle"
              onClick={() => update({ draft: s.data.draft_brief })}
            >
              Reset to Extracted
            </button>
          </div>

          <label className="field-label">
            <span>Project summary (confirmed facts only)</span>
            <textarea
              rows={3}
              value={d.project_summary}
              onChange={(e) => draft({ project_summary: e.target.value })}
            />
          </label>

          {d.sections.map((sec, idx) => (
            <label key={sec.pillar} className="field-label">
              <div className="field-head">
                <span>{sec.pillar}</span>
                {sec.content === "To be confirmed" && (
                  <span className="tag Missing">To be confirmed</span>
                )}
              </div>
              <textarea
                rows={2}
                value={sec.content}
                onChange={(e) =>
                  draft({
                    sections: d.sections.map((y, m) =>
                      m === idx ? { ...y, content: e.target.value } : y
                    ),
                  })
                }
              />
            </label>
          ))}

          <div className="group">
            <h3>Deliverables checklist</h3>
            {list.length === 0 ? (
              <div className="empty-state">No deliverables listed yet.</div>
            ) : (
              list.map((c) => (
                <div
                  key={c.id}
                  className={`checklist-row line ${c.checked ? "checked" : ""}`}
                >
                  <input
                    type="checkbox"
                    aria-label={`Done: ${c.text}`}
                    checked={c.checked}
                    onChange={(e) =>
                      updateChecklistItem(c.id, { checked: e.target.checked })
                    }
                  />
                  <input
                    type="text"
                    aria-label="Deliverable"
                    value={c.text}
                    onChange={(e) =>
                      updateChecklistItem(c.id, { text: e.target.value })
                    }
                  />
                  <Badge s={c.status} />
                  <button
                    type="button"
                    className="chip chip-danger"
                    onClick={() =>
                      draft({
                        deliverables_checklist: list.filter(
                          (y) => y.id !== c.id
                        ),
                      })
                    }
                  >
                    Delete
                  </button>
                </div>
              ))
            )}

            <form
              className="row line"
              onSubmit={(e) => {
                e.preventDefault();
                if (!add.trim()) return;
                draft({
                  deliverables_checklist: [
                    ...list,
                    {
                      id: `del_user_${Date.now()}`,
                      text: add.trim(),
                      status: "Unclear",
                      checked: false,
                      source_item_id: null,
                    },
                  ],
                });
                setAdd("");
              }}
            >
              <input
                type="text"
                aria-label="New deliverable"
                placeholder="Add a deliverable item…"
                value={add}
                onChange={(e) => setAdd(e.target.value)}
              />
              <button type="submit">Add deliverable</button>
            </form>
          </div>
        </div>
      )}

      {tab === 2 && (
        <div className="group" role="tabpanel">
          {s.questions.length === 0 ? (
            <div className="empty-state">
              No follow-up questions generated for this brief.
            </div>
          ) : (
            (["Critical Blocker", "Kickoff Clarification"] as const).map(
              (tier, n) => {
                const group = s.questions.filter((q) => q.tier === tier);
                if (group.length === 0) return null;
                return (
                  <div key={tier} className="group">
                    <div className="tier-head">
                      <span
                        className={`tier-dot ${
                          tier === "Critical Blocker" ? "blocker" : "kickoff"
                        }`}
                        aria-hidden="true"
                      />
                      <h3>
                        Tier {n + 1}: {tier}s ({group.length})
                      </h3>
                    </div>
                    {group.map((q) => (
                      <div key={q.id} className="card">
                        <div className="spread">
                          <label className="switch">
                            <input
                              type="checkbox"
                              checked={q.include}
                              onChange={(e) =>
                                updateQuestion(q.id, {
                                  include: e.target.checked,
                                })
                              }
                            />
                            Include in copy
                          </label>
                          <span className="pill">{q.pillar}</span>
                        </div>
                        <textarea
                          aria-label="Question"
                          rows={2}
                          value={q.question}
                          onChange={(e) =>
                            updateQuestion(q.id, { question: e.target.value })
                          }
                        />
                        <p className="muted">
                          <strong>Why it matters:</strong> {q.why_it_matters}
                        </p>
                      </div>
                    ))}
                  </div>
                );
              }
            )
          )}
        </div>
      )}
    </section>
  );
}

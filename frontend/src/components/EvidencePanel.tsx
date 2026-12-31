import { useEffect, useRef } from "react";
import type { AnalyzeResponse } from "@/types/brief";

export default function EvidencePanel({
  data,
  active,
}: {
  data: AnalyzeResponse;
  active: { id: string; n: number } | null;
}) {
  const box = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    box.current?.querySelector(".hit")?.scrollIntoView({
      behavior: "smooth",
      block: "center",
    });
  }, [active]);

  // Code points match Python string slice offsets (handles emoji accurately).
  const chars = Array.from(data.original_text);
  const cls: string[] = chars.map(() => "");

  // Paint active item last so it wins any overlapping span.
  [...data.audit_items]
    .sort((a, b) => Number(a.id === active?.id) - Number(b.id === active?.id))
    .forEach((item) => {
      if (item.span_start == null || item.span_end == null) return;
      for (
        let k = Math.max(0, item.span_start);
        k < Math.min(chars.length, item.span_end);
        k++
      ) {
        cls[k] = `${item.status}${item.id === active?.id ? " hit" : ""}`;
      }
    });

  const parts: { c: string; s: string }[] = [];
  chars.forEach((ch, k) => {
    const last = parts[parts.length - 1];
    if (last?.c === cls[k]) {
      last.s += ch;
    } else {
      parts.push({ c: cls[k], s: ch });
    }
  });

  return (
    <aside className="panel evidence">
      <div className="panel-head">
        <h2>Client’s words</h2>
        <span className="pill">{chars.length} chars verified</span>
      </div>

      <p className="source" ref={box}>
        {parts.map((part, k) =>
          part.c ? (
            <mark key={`${k}-${active?.n ?? 0}`} className={part.c}>
              {part.s}
            </mark>
          ) : (
            part.s
          )
        )}
      </p>

      <div className="legend">
        <span className="legend-item">
          <span className="swatch Confirmed" aria-hidden="true" />
          Confirmed quote
        </span>
        <span className="legend-item">
          <span className="swatch Unclear" aria-hidden="true" />
          Unclear wording
        </span>
      </div>

      {data.vague_terms.length > 0 && (
        <div className="group">
          <span className="section-label">
            Flagged vague language ({data.vague_terms.length})
          </span>
          <ul className="risk-list">
            {data.vague_terms.map((v, k) => (
              <li key={`${v.start}-${v.end}-${k}`} className="risk-item">
                <div className="spread">
                  <span className="risk-term">“{v.term}”</span>
                  <span className="risk-cat">
                    {v.category.replace(/_/g, " ")}
                  </span>
                </div>
                <span className="muted">{v.risk_reason}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </aside>
  );
}

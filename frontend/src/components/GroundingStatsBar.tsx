import type { AnalyzeResponse } from "@/types/brief";

export default function GroundingStatsBar({ data }: { data: AnalyzeResponse }) {
  const s = data.verification_stats;
  const tiles: { label: string; value: string | number; cls: string; isModel?: boolean }[] = [
    { label: "Archetype", value: data.detected_archetype, cls: "" },
    { label: "✓ Confirmed", value: s.confirmed_count, cls: "Confirmed" },
    { label: "⚠ Unclear", value: s.unclear_count, cls: "Unclear" },
    { label: "? Missing", value: s.missing_count, cls: "Missing" },
    { label: "Hallucinations Blocked", value: s.hallucinations_blocked, cls: "" },
    { label: "Fuzzy Recovered", value: s.fuzzy_matches_recovered, cls: "" },
    {
      label: "Latency",
      value: s.latency_ms < 1000 ? `${s.latency_ms}ms` : `${(s.latency_ms / 1000).toFixed(2)}s`,
      cls: "",
    },
    { label: "Model Used", value: s.model_used || "unknown", cls: "Model", isModel: true },
  ];

  return (
    <dl className="stats" aria-label="Verification statistics">
      {tiles.map((tile) => (
        <div key={tile.label} className={`stat-tile ${tile.cls}`}>
          <dt>{tile.label}</dt>
          <dd className={tile.isModel ? "model-val" : undefined}>{tile.value}</dd>
        </div>
      ))}
    </dl>
  );
}

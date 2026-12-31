import type { DetectedArchetype } from "@/types/brief";

/**
 * Exact client-side mirror of `backend/app/rubrics.py`'s `detect_archetype()`
 * keyword-weighted scoring table for instant Auto-mode UI feedback.
 */
const ARCHETYPE_KEYWORDS: Record<
  Exclude<DetectedArchetype, "General">,
  [RegExp, number][]
> = {
  "Web / App": [
    [/\bnext\.?js\b/i, 4],
    [/\breact(?:\s+native)?\b/i, 4],
    [/\bfastapi\b/i, 4],
    [/\bnode\.?js\b/i, 4],
    [/\bdjango\b/i, 4],
    [/\bshopify\b/i, 3],
    [/\bwordpress\b/i, 3],
    [/\bwebflow\b/i, 3],
    [/\be-?commerce\b/i, 3],
    [/\bweb\s+app(?:lication)?\b/i, 4],
    [/\bmobile\s+app\b/i, 4],
    [/\bios\b/i, 3],
    [/\bandroid\b/i, 3],
    [/\bflutter\b/i, 4],
    [/\bfull[- ]stack\b/i, 4],
    [/\bbackend\b/i, 3],
    [/\bfrontend\b/i, 3],
    [/\bdatabase\b/i, 3],
    [/\bpostgres(?:ql)?\b/i, 4],
    [/\bmongodb\b/i, 4],
    [/\bauthentication\b/i, 3],
    [/\bauth\b/i, 2],
    [/\blogin\b/i, 2],
    [/\bapi\s+integration\b/i, 4],
    [/\bapi\b/i, 2],
    [/\bpayment\s+gateway\b/i, 4],
    [/\bstripe\b/i, 3],
    [/\brazorpay\b/i, 3],
    [/\bcheckout\b/i, 2],
    [/\bdashboard\b/i, 2],
    [/\bdeployment\b/i, 3],
    [/\bhosting\b/i, 2],
    [/\bwebsite\b/i, 2],
    [/\bweb\s+site\b/i, 2],
    [/\blanding\s+page\b/i, 2],
    [/\bresponsive\s+site\b/i, 3],
    [/\bwebapp\b/i, 4],
    [/\bcms\b/i, 2],
    [/\bbooking\s+system\b/i, 3],
  ],
  "UI/UX Design": [
    [/\bfigma\s+prototype\b/i, 5],
    [/\bdesign\s+system\b/i, 5],
    [/\bui\s*\/\s*ux\b/i, 5],
    [/\bux\s+audit\b/i, 4],
    [/\buser\s+research\b/i, 4],
    [/\bwireframes?\b/i, 4],
    [/\bhigh[- ]fidelity\b/i, 4],
    [/\bfigma\b/i, 4],
    [/\bprototyp(?:e|es|ing)\b/i, 3],
    [/\bmockups?\b/i, 3],
    [/\buser\s+flows?\b/i, 3],
    [/\bcomponent\s+library\b/i, 4],
    [/\bresponsive\s+breakpoints?\b/i, 4],
    [/\bstyle\s+guide\b/i, 3],
    [/\bbrand\s+guidelines?\b/i, 3],
    [/\bvisual\s+identity\b/i, 3],
    [/\bui\s+design\b/i, 4],
    [/\bux\s+design\b/i, 4],
    [/\binterface\s+design\b/i, 4],
    [/\bredesign\b/i, 2],
    [/\blogo\s+design\b/i, 3],
    [/\bdesign\s+handoff\b/i, 4],
    [/\bscreens?\b/i, 2],
    [/\btypography\b/i, 2],
    [/\bcolor\s+palette\b/i, 3],
  ],
  "Content / Marketing": [
    [/\bseo\s+blog\b/i, 5],
    [/\bcontent\s+calendar\b/i, 5],
    [/\bsocial\s+media\s+calendar\b/i, 5],
    [/\bemail\s+sequence\b/i, 4],
    [/\bemail\s+campaign\b/i, 4],
    [/\bcopywriting\b/i, 4],
    [/\bblog\s+posts?\b/i, 4],
    [/\barticles?\b/i, 3],
    [/\bnewsletter\b/i, 3],
    [/\bsocial\s+media\b/i, 3],
    [/\binstagram\b/i, 3],
    [/\blinkedin\b/i, 3],
    [/\bcaption(?:s)?\b/i, 3],
    [/\bcase\s+stud(?:y|ies)\b/i, 3],
    [/\bwhite\s*paper\b/i, 4],
    [/\bseo\b/i, 3],
    [/\bkeyword\s+research\b/i, 4],
    [/\bad\s+copy\b/i, 4],
    [/\bmarketing\s+campaign\b/i, 4],
    [/\bmeta\s+ads\b/i, 4],
    [/\bgoogle\s+ads\b/i, 4],
    [/\blanding\s+page\s+copy\b/i, 4],
    [/\bproduct\s+descriptions?\b/i, 3],
    [/\breels?\s+scripts?\b/i, 4],
    [/\bword\s+count\b/i, 3],
    [/\bbrand\s+voice\b/i, 3],
    [/\bcontent\s+strategy\b/i, 4],
  ],
};

export function detectArchetypeLocal(text: string): DetectedArchetype {
  if (!text || !text.trim()) return "General";

  const entries = (
    Object.entries(ARCHETYPE_KEYWORDS) as [
      Exclude<DetectedArchetype, "General">,
      [RegExp, number][],
    ][]
  ).map(([archetype, patterns]) => {
    const score = patterns.reduce(
      (sum, [regex, weight]) => sum + (regex.test(text) ? weight : 0),
      0
    );
    return [archetype, score] as const;
  });

  entries.sort((a, b) => b[1] - a[1]);
  const [topArchetype, topScore] = entries[0];
  const runnerUpScore = entries[1]?.[1] ?? 0;

  if (topScore < 2 || topScore === runnerUpScore) {
    return "General";
  }
  return topArchetype;
}

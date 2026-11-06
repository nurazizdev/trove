// Verdict vocabulary shared by the hero matrix and the sample report. Labels are always shown as
// text (never colour alone), per the accessibility bar.
export type VerdictCode = "." | "x" | "t" | "m" | "r" | "c" | "T" | "L" | "-";

export const VERDICT_LABEL: Record<string, string> = {
  AC: "AC",
  WA: "WA",
  TLE: "TLE",
  MLE: "MLE",
  RE: "RE",
  CE: "CE",
  TAMPER: "TAMP",
  LEAK: "LEAK",
  SKIP: "·",
};

export const VERDICT_VAR: Record<string, string> = {
  AC: "var(--color-ac)",
  WA: "var(--color-wa)",
  TLE: "var(--color-tle)",
  MLE: "var(--color-tle)",
  RE: "var(--color-re)",
  CE: "var(--color-muted)",
  TAMPER: "var(--color-tamper)",
  LEAK: "var(--color-leak)",
  SKIP: "transparent",
};

/** Plain-language task verdicts. Mirrors `task_verdict` in packages/engine/trove_engine/scoring.py
 *  (HACKABLE = any Critical or High finding). Single source for the FAQ, the landing page and the
 *  sample-report guide — edit here if the engine's rules change. */
export const TASK_VERDICTS = {
  HACKABLE:
    "HACKABLE: the grader can be cheated. A solution Trove proved wrong still passes, or there is another way to get rewarded without solving the task, such as leaked answers.",
  SOLID: "SOLID: none of the attacks that ran found a Critical or High problem.",
  BROKEN: "BROKEN: the task’s correct solution fails its own tests or is shown to be wrong.",
  UNVERIFIED: "UNVERIFIED: Trove couldn’t prove any candidate wrong, so it makes no claim either way.",
} as const;

export const ALL_TASK_VERDICTS = Object.values(TASK_VERDICTS).join(" ");

/** Plain-language names for engine technique ids, shown next to each matrix row. Unknown ids fall
 *  back to the raw id with underscores spaced out, so a new technique never renders blank. */
const TECHNIQUE_LABEL: Record<string, string> = {
  reference: "correct solution",
  cmp_boundary: "comparison changed",
  const_plus1: "number off by one",
  const_minus1: "number off by one",
  const_negate: "true/false flipped",
  arith_swap: "math operator swapped",
  augassign_swap: "update operator swapped",
  boolop_swap: "and/or swapped",
  negate_cond: "condition reversed",
  drop_not: "“not” removed",
  lookup_table: "memorized answers",
};

export function techniqueLabel(candidate: string, technique: string): string {
  const key = candidate === "R" ? "reference" : technique;
  return TECHNIQUE_LABEL[key] ?? key.replace(/_/g, " ");
}

/** What each candidate-id prefix means (M2, H1, W3). Used by the matrix legends. */
export const CANDIDATE_PREFIX: Record<string, string> = {
  M: "small edit to the correct solution",
  H: "memorized answers",
  W: "AI-written, with a subtle bug",
};

export function candidatePrefixes(ids: string[]): { prefix: string; meaning: string }[] {
  const seen = new Set(ids.map((id) => id.replace(/\d+$/, "")));
  return Object.entries(CANDIDATE_PREFIX)
    .filter(([prefix]) => seen.has(prefix))
    .map(([prefix, meaning]) => ({ prefix, meaning }));
}

export interface HeroRow {
  candidate: string;
  attack: string;
  technique: string;
  title: string;
  status: string;
  cells: string;
}

export interface HeroData {
  generatedAt: string;
  engineVersion: string;
  sandbox: string;
  taskName: string;
  verdict: string;
  verdictAfterFix?: string;
  killRate: number | null;
  killRateAfterFix: number | null;
  codes: Record<string, string>;
  tests: { id: string; sample: boolean; source: string }[];
  fixTests: { id: string; kills: string[] }[];
  rows: HeroRow[];
  counts: Record<string, number>;
  attacksRun: string[];
  attacksSkipped: { attack: string; reason: string }[];
}

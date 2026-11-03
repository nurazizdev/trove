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

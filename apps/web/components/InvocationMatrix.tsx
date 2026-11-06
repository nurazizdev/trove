"use client";

import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { MatrixLegend } from "./MatrixLegend";
import { type HeroData, VERDICT_LABEL, VERDICT_VAR, techniqueLabel } from "./verdict";

/**
 * The hero's signature: a real invocation matrix from a live engine run.
 *
 * Beat 1: cells fill in column by column; the reference is all AC, survivors show AC where they
 * should be WA (labelled "AC · should be WA"). Beat 2: "+N tests" — survivors flip to WA and the
 * kill rate animates to 100%. Respects prefers-reduced-motion by rendering the final (post-fix)
 * state immediately. The first frame is always meaningful (headers + reference visible).
 *
 * Accessible: a real table with row/column headers and per-cell text labels; an aria-live caption
 * announces the verdict. Colour is never the only signal.
 */
export function InvocationMatrix({ data }: { data: HeroData }) {
  const prefersReduced = usePrefersReducedMotion();
  const [animPhase, setAnimPhase] = useState<0 | 1 | 2>(0); // 0 filling, 1 attacked, 2 fixed
  const [animFill, setAnimFill] = useState(0);
  const started = useRef(false);

  const testCount = data.tests.length;
  const survivorIds = useMemo(
    () => new Set(data.rows.filter((r) => r.status === "survived").map((r) => r.candidate)),
    [data.rows],
  );

  useEffect(() => {
    // With reduced motion we show the final state (derived below), so no animation runs.
    if (prefersReduced || started.current) return;
    started.current = true;
    let col = 0;
    const fill = setInterval(() => {
      col += 1;
      setAnimFill(col);
      if (col >= testCount) {
        clearInterval(fill);
        setAnimPhase(1);
      }
    }, 90);
    const toFixed = setTimeout(() => setAnimPhase(2), 2600 + testCount * 90);
    return () => {
      clearInterval(fill);
      clearTimeout(toFixed);
    };
  }, [prefersReduced, testCount]);

  // Derive what to show: reduced motion jumps straight to the final (post-fix) state.
  const phase: 0 | 1 | 2 = prefersReduced ? 2 : animPhase;
  const fillCols = prefersReduced ? testCount : animFill;
  // Real measured numbers (from pnpm demo:generate), never hard-coded.
  const afterFixRate = data.killRateAfterFix ?? 1;
  const afterFixVerdict = data.verdictAfterFix ?? "SOLID";
  const killRate = phase === 2 ? afterFixRate : (data.killRate ?? 0);
  const fixCount = data.fixTests.length;
  // Verdicts that can appear in the table (fix columns only ever show AC or WA).
  const legendVerdicts = useMemo(() => {
    const seen = new Set<string>(fixCount > 0 ? ["AC", "WA"] : []);
    for (const r of data.rows) for (const ch of r.cells) seen.add(data.codes[ch] ?? "SKIP");
    return [...seen];
  }, [data.rows, data.codes, fixCount]);

  return (
    <figure className="matrix-figure" aria-labelledby="matrix-cap">
      <div className="matrix-topline mono">
        <span className={`verdict-chip ${phase === 2 ? (afterFixVerdict === "SOLID" ? "solid" : "hackable") : "hackable"}`}>
          {phase === 2 ? afterFixVerdict : data.verdict}
        </span>
        <span className="kr" aria-hidden="true">
          kill rate <AnimatedPct value={killRate} />
        </span>
        {phase === 2 && fixCount > 0 && <span className="added">+{fixCount} test{fixCount > 1 ? "s" : ""}</span>}
      </div>
      <div className="matrix-scroll">
        <table className="hero-matrix mono">
          <caption id="matrix-cap" className="sr-only">
            Invocation matrix for the task “{data.taskName}”: {data.rows.length} candidates against{" "}
            {testCount} tests. {survivorIds.size} wrong solutions are accepted by the grader until Trove adds{" "}
            {fixCount} test{fixCount === 1 ? "" : "s"}, raising the kill rate to 100%.
          </caption>
          <thead>
            <tr>
              <th scope="col" className="rowhead-col">
                <span className="sr-only">candidate</span>
              </th>
              {data.tests.map((t, i) => (
                <th scope="col" key={t.id} className={t.sample ? "is-sample" : ""} title={t.id}>
                  T{i + 1}
                </th>
              ))}
              {phase === 2 &&
                data.fixTests.map((f, i) => (
                  <th scope="col" key={f.id} className="is-fix" title={`added by Trove: ${f.id}`}>
                    +{i + 1}
                  </th>
                ))}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((row) => {
              const isSurvivor = survivorIds.has(row.candidate);
              return (
                <tr key={row.candidate} className={isSurvivor ? "is-survivor" : row.status === "reference" ? "is-ref" : ""}>
                  <th scope="row" title={`${row.technique}: ${row.title}`}>
                    <span className="cid">{row.candidate}</span>
                    <span className="ctech">
                      {row.status === "possibly_equivalent" ? "may be correct" : techniqueLabel(row.candidate, row.technique)}
                    </span>
                  </th>
                  {data.tests.map((t, i) => {
                    const code = row.cells[i] ?? "-";
                    const verdict = data.codes[code] ?? "SKIP";
                    const shown = i < fillCols || prefersReduced;
                    return (
                      <Cell key={t.id} verdict={verdict} shown={shown} survivorBeat={isSurvivor && phase >= 1} />
                    );
                  })}
                  {phase === 2 &&
                    data.fixTests.map((f) => {
                      // A fix test kills the survivors it covers (WA); others stay AC.
                      const kills = f.kills.includes(row.candidate);
                      const verdict = kills ? "WA" : "AC";
                      return <Cell key={f.id} verdict={verdict} shown survivorBeat={false} />;
                    })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <figcaption className="matrix-foot mono" aria-live="polite">
        {phase < 2 ? (
          <>
            <span className="dot wa" /> {survivorIds.size} wrong solution{survivorIds.size === 1 ? "" : "s"} pass every
            test — <em>AC where it should be WA</em>
          </>
        ) : (
          <>
            <span className="dot ac" /> {fixCount > 0 ? `Trove added ${fixCount} test${fixCount === 1 ? "" : "s"}: ` : ""}every
            proven-wrong solution now fails at least one
          </>
        )}
      </figcaption>
      <MatrixLegend
        candidateIds={data.rows.map((r) => r.candidate)}
        verdicts={legendVerdicts}
        hasUnproven={data.rows.some((r) => r.status === "possibly_equivalent")}
        showAddedTests={fixCount > 0}
        showKillRate
      />
      <p className="matrix-provenance mono">
        real run · engine {data.engineVersion} · sandbox {data.sandbox} · {data.counts.generated} candidates
      </p>
    </figure>
  );
}

function Cell({ verdict, shown, survivorBeat }: { verdict: string; shown: boolean; survivorBeat: boolean }) {
  const label = VERDICT_LABEL[verdict] ?? "·";
  const color = VERDICT_VAR[verdict] ?? "transparent";
  const accepted = verdict === "AC" || verdict === "TAMPER" || verdict === "LEAK";
  return (
    <td
      className={`cell ${shown ? "shown" : ""} ${survivorBeat && accepted ? "pulse" : ""}`}
      style={{ ["--cell" as string]: color }}
      aria-label={verdict}
    >
      <span>{shown ? label : ""}</span>
    </td>
  );
}

function AnimatedPct({ value }: { value: number }) {
  const [shown, setShown] = useState(value);
  useEffect(() => {
    let raf = 0;
    const start = shown;
    const t0 = performance.now();
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / 600);
      setShown(start + (value - start) * k);
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);
  return <strong>{Math.round(shown * 100)}%</strong>;
}

function usePrefersReducedMotion(): boolean {
  return useSyncExternalStore(
    (onChange) => {
      const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
      mq.addEventListener("change", onChange);
      return () => mq.removeEventListener("change", onChange);
    },
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    () => false, // server snapshot: assume motion is allowed (the hero's first frame is meaningful)
  );
}

import type { Metadata } from "next";

export const metadata: Metadata = { title: "Docs — CLI", description: "The trove command line." };

const USAGE = `trove doctor                      # check Python, Docker, sandbox, keys, versions
trove init [path] --family io     # scaffold a native task
trove check <path|dataset>        # attack a task/dataset, write a report
  --preset quick|standard|deep
  --attacks mutation,hardcode,leakage,reliability,checker,llm,tamper
  --sample N --jobs N --max-cost USD --sandbox docker|local|cloud
  --unsafe-local --seed N --out ./trove-report --ci
trove fix <path> [--apply]        # propose / write the minimal killing tests
trove report <report.json> --html # render a saved report
trove login | submit | certify    # hosted mode (local server by default)`;

export default function CliDoc() {
  return (
    <>
      <p className="kicker">Reference</p>
      <h1 style={{ fontSize: 32 }}>CLI</h1>
      <pre>
        <code>{USAGE}</code>
      </pre>
      <h2>CI mode</h2>
      <p>
        <code>trove check --ci</code> prints machine-readable output and exits non-zero when Critical or High
        findings exceed the threshold, so it gates a pull request.
      </p>
      <h2>Offline</h2>
      <p>Everything works offline except LLM calls. The engine is open-source under Apache-2.0.</p>
    </>
  );
}

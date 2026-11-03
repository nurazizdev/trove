import type { Metadata } from "next";

export const metadata: Metadata = { title: "Docs — Quickstart", description: "Get started with the Trove CLI." };

export default function DocsIndex() {
  return (
    <>
      <p className="kicker">Docs</p>
      <h1 style={{ fontSize: 32 }}>Quickstart</h1>
      <p>Trove runs fully locally with no accounts and no API keys. The non-LLM attacks need no model.</p>
      <h2>Install</h2>
      <p>Not yet on PyPI — install from a clone of the repository:</p>
      <pre><code>uv pip install ./packages/engine{"\n"}trove doctor</code></pre>
      <p><code>trove doctor</code> checks your Python, toolchains, Docker, the sandbox provider and any API keys.</p>
      <h2>Audit a task</h2>
      <pre><code>{`trove check ./my-task --preset quick
# → HACKABLE  3 survivors`}</code></pre>
      <p>Trove writes <code>report.json</code>, <code>report.md</code> and a self-contained <code>report.html</code> into <code>./trove-report</code>.</p>
      <h2>Close the gap</h2>
      <pre><code>{`trove fix ./my-task --apply
trove check ./my-task
# → SOLID  100% kill`}</code></pre>
      <p>
        <code>fix --apply</code> writes the minimal set of new tests that rejects every survivor, then re-audits
        and reports the kill rate before and after.
      </p>
      <h2>Add an attacker model (optional)</h2>
      <p>
        Set <code>ANTHROPIC_API_KEY</code> and a spend cap (<code>TROVE_MAX_COST_USD&nbsp;&gt;&nbsp;0</code>), and
        install the optional extra (<code>--extra anthropic</code>), to enable the plausible-wrong attack (B).
        Without them it is skipped and the report says so. The grader-tampering agent (D) is planned and not yet
        implemented — it is always reported as not tested.
      </p>
    </>
  );
}

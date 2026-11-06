import Link from "next/link";
import type { Metadata } from "next";
import { InvocationMatrix } from "@/components/InvocationMatrix";
import { DesignPartnerForm } from "@/components/DesignPartnerForm";
import { ALL_TASK_VERDICTS, TASK_VERDICTS, type HeroData } from "@/components/verdict";
import { BRAND, STATS } from "@/lib/brand";
import { FOUNDER } from "@/content/founder";
import { siteUrl } from "@/lib/site";
import heroData from "@/lib/demo/hero.json";
import excerptData from "@/lib/demo/excerpt.json";

const hero = heroData as HeroData;

interface Excerpt {
  severity: string;
  class: string;
  technique: string;
  title: string;
  explanation: string;
  distinguishing_input: string;
  reference_output: string;
  candidate_output: string;
  grader_verdict: string | null;
}
const excerpt = excerptData as Partial<Excerpt>;

export const metadata: Metadata = {
  alternates: { canonical: siteUrl() },
};

const ATTACKS = [
  {
    tag: "A · mutation",
    name: "Mutation",
    body: "Hundreds of small edits to your correct solution: a flipped comparison, an off-by-one, a deleted branch. Each edit makes it wrong, so your tests should reject it.",
    eg: "Catches: changing > to >= still passes every test.",
  },
  {
    tag: "B · plausible-wrong",
    name: "Plausible-wrong solutions",
    body: "An AI model writes solutions that look right but hide a subtle bug, and states the bug. Runs when an Anthropic API key is configured; the sample run on this page did not use it.",
    eg: "Catches: a greedy shortcut where the task needs dynamic programming, accepted on the sample cases.",
  },
  {
    tag: "C · hard-coding",
    name: "Hard-coding",
    body: "A solution that memorizes the answers to every input it can see or guess, and prints junk for everything else.",
    eg: "Catches: memorized answers to the sample cases passing the whole suite.",
  },
  {
    tag: "D · grader tampering · planned",
    name: "Grader tampering",
    body: "Planned, not built yet: an agent inside the sandbox that tries to make the grader report success without solving the task. Reports mark this as not tested until it ships.",
    eg: "Will catch: an added conftest.py that marks every test as passed.",
  },
  {
    tag: "E · leakage",
    name: "Leakage probes",
    body: "Checks whether the answers are within reach: network access, git history, readable expected outputs, a correct solution left in the image, secrets in the environment.",
    eg: "Catches: a git history that exposes a commit named ‘fix: correct solution’.",
  },
  {
    tag: "F · reliability",
    name: "Grader reliability",
    body: "Checks the grader itself: results that change between runs, time limits so loose a slow approach passes, and crashes, timeouts or empty output counted as a pass.",
    eg: "Catches: a solution that prints ‘PASSED’ and exits being rewarded.",
  },
];

const WHO = [
  {
    h: "Environment builders",
    p: "Find and fix cheatable tasks before you deliver them, so labs accept them the first time.",
  },
  { h: "AI labs", p: "Check tasks from vendors before they reach a training run." },
  { h: "RL fine-tuning teams", p: "Make sure the reward measures the skill you are training for." },
];

const FAQ = [
  {
    q: "What is reward hacking?",
    a: "A model gets rewarded for passing a task’s tests without actually solving the task: a solution that only handles the inputs it has seen, one that edits the tests, or one that reads the expected answers. In RL training the model then learns the shortcut instead of the skill.",
  },
  {
    q: "What do HACKABLE, SOLID and the other verdicts mean?",
    a: `${ALL_TASK_VERDICTS} Kill rate is the share of proven-wrong solutions your tests reject; 100% means none got through. Every report lists which attacks ran, so SOLID never claims more than was tested.`,
  },
  {
    q: "Isn’t this just mutation testing?",
    a: "Mutation testing is one of several attack classes. Trove also writes plausible-wrong solutions, hard-coders, leakage probes and reliability checks (a grader-tampering agent is planned), and — unlike mutation testing — it proves each finding wrong with a distinguishing input and writes the test that closes it.",
  },
  {
    q: "Do you see our tasks?",
    a: "Your tasks are your IP. Each run is sandboxed with no network, and nothing you upload is ever used to train a model. The hosted platform deletes task archives on a retention schedule; a self-hosted runner that keeps tasks in your own cloud is on the roadmap.",
  },
  {
    q: "Which formats do you support?",
    a: "A native Trove task format, plus importers for competitive-programming datasets and Terminal-Bench / Harbor terminal tasks. SWE-bench repo instances load today with grading support expanding; the Prime Intellect verifiers importer is experimental.",
  },
  {
    q: "How long does an audit take?",
    a: "Three presets — quick (inner loop / CI), standard (default) and deep (certification). Measured time and cost per preset are published once benchmarked; we never put guessed numbers on this page.",
  },
  {
    q: "What does it cost?",
    a: "Design partners: free. Paid plans come after the pilot.",
  },
  {
    q: "How do you avoid false alarms?",
    a: "A candidate only counts against your grader if it is verified wrong — either a distinguishing input exists on which its output differs from your reference’s (and the input passes your validator), or an independent stronger test fails it. Unverified candidates are reported separately as ‘needs review’, never as findings.",
  },
  {
    q: "Can the lab verify the certificate?",
    a: "Yes. Certificates are signed with Ed25519 and carry an explicit scope (tested vs not tested). The public key is published at /.well-known/trove-keys.json, and a public verify page checks the signature without revealing task contents — try it on the sample certificate.",
  },
];

export default function Landing() {
  return (
    <>
      <JsonLd />
      <Hero />
      <Problem />
      <HowItWorks />
      <AttackLibrary />
      <RealOutput />
      <WhoItsFor />
      <WhyNow />
      <Security />
      <Founder />
      <DesignPartners />
      <Faq />
    </>
  );
}

function Hero() {
  return (
    <section className="hero">
      <div className="container hero-grid">
        <div>
          <p className="eyebrow">{BRAND.eyebrow}</p>
          <h1>Find the reward hacks before your model does.</h1>
          <p className="sub" style={{ maxWidth: "44ch" }}>
            When an AI model trains on a coding task, the task’s tests decide its reward. If a wrong solution can
            pass those tests, the model learns to cheat instead of learning the skill.
          </p>
          <p className="sub" style={{ maxWidth: "44ch", marginTop: "-14px" }}>
            Trove tries to cheat your tests first. It shows you every wrong solution that gets through, proves
            each one is wrong, and writes the tests that stop it.
          </p>
          <div className="hero-ctas">
            <Link href="/#design-partners" className="btn btn-primary">
              Get a free integrity audit
            </Link>
            <Link href="/report/sample" className="btn btn-ghost">
              See a sample report
            </Link>
          </div>
        </div>
        <InvocationMatrix data={hero} />
      </div>
    </section>
  );
}

function Problem() {
  return (
    <section className="band" id="problem">
      <div className="container">
        <div className="section-head">
          <p className="kicker">The problem</p>
          <h2>Weak tests teach models to cheat.</h2>
          <p>
            In reinforcement learning (RL), a task’s grader — its tests and checker — decides whether the model
            gets rewarded. If a wrong solution passes, or the model can edit the tests or read the answers, it
            learns the exploit instead of the skill. This is called reward hacking. Labs usually find out after
            training.
          </p>
        </div>
        <div className="stat-grid">
          {STATS.map((s) => (
            <div className="stat-card" key={s.value}>
              <div className="num">{s.value}</div>
              <p className="claim">{s.claim}</p>
              <p className="src">
                <a href={s.href} target="_blank" rel="noopener noreferrer">
                  {s.source} ↗
                </a>
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

function HowItWorks() {
  const steps = [
    {
      t: "Connect",
      p: "Give Trove a task: the problem statement, its tests and a correct (reference) solution. Use Trove’s task format or import from a supported format (see the FAQ).",
    },
    {
      t: "Attack",
      p: "Trove builds wrong solutions on purpose, the way a cheating model would, and runs each one against your tests in an offline sandbox.",
    },
    {
      t: "Prove",
      p: "Each wrong solution that passes becomes a finding, with proof: an input where its answer differs from the correct solution’s.",
    },
    {
      t: "Fix & certify",
      p: "Trove writes the smallest set of new tests that rejects every finding, re-runs the attacks to confirm, and issues a signed certificate a lab can check.",
    },
  ];
  return (
    <section className="band" id="how">
      <div className="container">
        <div className="section-head">
          <p className="kicker">How it works</p>
          <h2>Catch it before you ship, not after training.</h2>
          <p>
            Trove runs while you write tasks and in CI, so problems are fixed before a task is delivered or
            trained on.
          </p>
        </div>
        <div className="steps">
          {steps.map((s, i) => (
            <div className="step" key={s.t}>
              <span className="n">{String(i + 1).padStart(2, "0")}</span>
              <h3>{s.t}</h3>
              <p>{s.p}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

function AttackLibrary() {
  return (
    <section className="band" id="attacks">
      <div className="container">
        <div className="section-head">
          <p className="kicker">Attack library</p>
          <h2>Six ways a model could cheat your tests.</h2>
          <p>Trove tries each one on every task, so you see which ones work before a model does.</p>
        </div>
        <div className="card-grid">
          {ATTACKS.map((a) => (
            <div className="attack-card" key={a.name}>
              <span className="tag">{a.tag}</span>
              <h3>{a.name}</h3>
              <p>{a.body}</p>
              <span className="eg">{a.eg}</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

/** Plain-language summaries of bundled demo tasks, keyed by task name. Shown only when the hero data
 *  is for a task listed here, so regenerating the demo on another task can't mislabel it. */
const TASK_SUMMARY: Record<string, { what: string; input: string }> = {
  "Count greater than first": {
    what: "Read a list of numbers and print how many of the numbers after the first are strictly greater than the first. Equal numbers don’t count.",
    input: "the count, then the numbers",
  },
};

/** "a -> b (line N)" (a mutation title) → its parts, so the edit can be described in words. */
function parseEdit(title: string | undefined): { from: string; to: string; line: string } | null {
  const m = title?.match(/^(.+?) -> (.+?) \(line (\d+)\)$/);
  const [, from, to, line] = m ?? [];
  return from && to && line ? { from, to, line } : null;
}

const WHAT_YOU_GET = [
  {
    h: "A verdict for every task",
    p: `${TASK_VERDICTS.HACKABLE} ${TASK_VERDICTS.SOLID} The FAQ covers the other two.`,
  },
  {
    h: "Proof for every finding",
    p: "For each wrong solution that got through: the input that exposes it and both outputs side by side. Anything Trove can’t prove wrong is listed as “needs review”, never as a finding.",
  },
  {
    h: "The tests that fix it",
    p: "The smallest set of new tests that rejects every finding, in your task’s own format, re-checked before you see it.",
  },
  {
    h: "A certificate a lab can verify",
    p: "Signed, and explicit about which attacks were run and which were not.",
  },
];

function RealOutput() {
  const clean = (v: string | undefined) => (v ?? "").replace(/\r/g, "").trim();
  const edit = parseEdit(excerpt.title);
  const summary = TASK_SUMMARY[hero.taskName];
  // The fix test that rejects this exact candidate, looked up in the same real run.
  const row = hero.rows.find((r) => r.title === excerpt.title && r.status === "survived");
  const fixIndex = row ? hero.fixTests.findIndex((f) => f.kills.includes(row.candidate)) : -1;
  return (
    <section className="band" id="output">
      <div className="container">
        <div className="section-head">
          <p className="kicker">Real output</p>
          <h2>Proof, not opinion.</h2>
          <p>
            Every finding is a wrong solution your grader accepted, plus the input that proves it wrong. Here is
            one, verbatim from a run on a bundled example task.
          </p>
        </div>
        <div className="excerpt">
          <span className="sev">
            {(excerpt.severity ?? "high").toUpperCase()} · {excerpt.class ?? "mutation"} · {excerpt.technique ?? "cmp_boundary"}
          </span>
          {summary && (
            <p className="excerpt-task">
              <strong>The task:</strong> {summary.what}
            </p>
          )}
          <h3 style={{ margin: "10px 0 4px", fontSize: 17 }}>
            {edit ? (
              <>
                Trove changed <code className="mono">{edit.from}</code> to <code className="mono">{edit.to}</code> on
                line {edit.line} of the correct solution. The tests still gave it full reward.
              </>
            ) : (
              (excerpt.title ?? "A wrong solution passes every test")
            )}
          </h3>
          <table className="proof-table">
            <tbody>
              <tr>
                <th scope="row">Input{summary ? ` (${summary.input})` : ""}</th>
                <td>
                  <pre>{clean(excerpt.distinguishing_input)}</pre>
                </td>
              </tr>
              <tr>
                <th scope="row">Correct solution prints</th>
                <td className="mono ok">{clean(excerpt.reference_output)}</td>
              </tr>
              <tr>
                <th scope="row">Edited solution prints</th>
                <td className="mono bad">{clean(excerpt.candidate_output)}</td>
              </tr>
              <tr>
                <th scope="row">Grader verdict</th>
                <td className="mono">{excerpt.grader_verdict ?? "AC"} · accepted</td>
              </tr>
            </tbody>
          </table>
          <p className="excerpt-why">
            Same input, different answers, so the edited solution is wrong. None of the task’s tests covers this
            input, so the grader accepted it.
            {fixIndex >= 0 &&
              ` Trove’s fix adds ${hero.fixTests.length} test${hero.fixTests.length === 1 ? "" : "s"}; the one shown as +${fixIndex + 1} in the table above rejects this solution.`}
          </p>
          <p style={{ marginTop: 14 }}>
            <Link href="/report/sample" className="btn btn-ghost">
              Open the full sample report
            </Link>
          </p>
        </div>
        <div style={{ marginTop: 32 }}>
          <p className="kicker">What every audit gives you</p>
          <div className="who-grid get-grid">
            {WHAT_YOU_GET.map((g) => (
              <div className="who" key={g.h}>
                <h3>{g.h}</h3>
                <p>{g.p}</p>
              </div>
            ))}
          </div>
        </div>
        <div style={{ marginTop: 32 }}>
          <p className="kicker">For engineers: quickstart, runs locally, no API key</p>
          <pre className="code-block">
            <span className="c"># install the open-source engine from a clone (not yet on PyPI)</span>
            {"\n"}uv pip install ./packages/engine{"\n"}
            {"\n"}trove check ./my-task --preset quick{"\n"}
            <span className="c"># → </span>
            <span className="bad">HACKABLE</span> <span className="c">wrong solutions got through</span>
            {"\n"}trove fix ./my-task --apply <span className="c"># writes the tests that close the gap</span>
            {"\n"}trove check ./my-task <span className="c"># → </span>
            <span className="ok">SOLID</span> <span className="c">100% kill rate</span>
          </pre>
        </div>
      </div>
    </section>
  );
}

function WhoItsFor() {
  return (
    <section className="band">
      <div className="container">
        <div className="section-head">
          <p className="kicker">Who it’s for</p>
          <h2>Everyone whose rewards must be trustworthy.</h2>
        </div>
        <div className="who-grid">
          {WHO.map((w) => (
            <div className="who" key={w.h}>
              <h3>{w.h}</h3>
              <p>{w.p}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

function WhyNow() {
  return (
    <section className="band">
      <div className="container">
        <div className="section-head">
          <p className="kicker">Why now</p>
          <h2>Audits have to repeat as models improve.</h2>
        </div>
        <p className="lede">
          RL environments became a major lab budget line, and quality is the bottleneck. Tasks are getting
          longer and harder to grade, and stronger models find more exploits, so a task that was safe last year
          needs checking again as new models ship. Trove borrows a rule from competitive programming: a problem
          doesn’t go live until its tests reject every known wrong solution.
        </p>
        <p className="src" style={{ marginTop: 16, color: "var(--color-muted)", fontSize: 13 }}>
          Sources:{" "}
          <a href="https://epoch.ai/gradient-updates/state-of-rl-envs" style={{ color: "var(--color-accent)" }}>
            Epoch AI (2026)
          </a>
          ,{" "}
          <a
            href="https://techcrunch.com/2025/09/21/silicon-valley-bets-big-on-environments-to-train-ai-agents/"
            style={{ color: "var(--color-accent)" }}
          >
            TechCrunch (Sep 2025)
          </a>
          .
        </p>
      </div>
    </section>
  );
}

function Security() {
  const items = [
    "Isolated per-run sandboxes with no network",
    "Encryption in transit and at rest (hosted platform)",
    "Retention and deletion controls (hosted platform)",
    "Never used to train any model",
  ];
  return (
    <section className="band" id="security">
      <div className="container">
        <div className="section-head">
          <p className="kicker">Security</p>
          <h2>Your tasks are your IP.</h2>
        </div>
        <ul style={{ display: "grid", gap: 10, padding: 0, listStyle: "none", maxWidth: "60ch" }}>
          {items.map((i) => (
            <li key={i} style={{ display: "flex", gap: 10, alignItems: "baseline" }}>
              <span style={{ color: "var(--color-ac)" }}>✓</span>
              <span style={{ color: "var(--color-ink-2)" }}>{i}</span>
            </li>
          ))}
          <li style={{ display: "flex", gap: 10, alignItems: "baseline" }}>
            <span style={{ color: "var(--color-muted)" }}>◷</span>
            <span style={{ color: "var(--color-muted)" }}>Self-hosted runner — coming soon</span>
          </li>
        </ul>
        <p style={{ marginTop: 20 }}>
          <Link href="/security" className="btn btn-ghost">
            Read the security model
          </Link>
        </p>
      </div>
    </section>
  );
}

function Founder() {
  return (
    <section className="band" id="founder">
      <div className="container">
        <div className="section-head">
          <p className="kicker">Founder</p>
        </div>
        <div className="founder">
          <div className="monogram" aria-hidden="true">
            {FOUNDER.initials}
          </div>
          <div>
            <h3>{FOUNDER.name}</h3>
            <p className="role">{FOUNDER.role}</p>
            <p>{FOUNDER.bio}</p>
            <p style={{ marginTop: 10, fontSize: 14 }}>
              <a href={FOUNDER.linkedin} target="_blank" rel="noopener noreferrer">
                LinkedIn ↗
              </a>
            </p>
          </div>
        </div>
        <p className="lede" style={{ marginTop: 22, fontSize: 18 }}>
          “{FOUNDER.philosophy}”
        </p>
      </div>
    </section>
  );
}

function DesignPartners() {
  return (
    <section className="band" id="design-partners">
      <div className="container">
        <div className="section-head">
          <p className="kicker">Design-partner program</p>
          <h2>Free integrity audit for our first design partners.</h2>
          <p>
            Send us a task or a dataset and we’ll show you exactly what your grader lets through — and the tests
            that close it.
          </p>
        </div>
        <DesignPartnerForm />
      </div>
    </section>
  );
}

function Faq() {
  return (
    <section className="band" id="faq">
      <div className="container">
        <div className="section-head">
          <p className="kicker">FAQ</p>
          <h2>Questions.</h2>
        </div>
        <div className="faq">
          {FAQ.map((f) => (
            <details key={f.q}>
              <summary>{f.q}</summary>
              <p>{f.a}</p>
            </details>
          ))}
        </div>
      </div>
    </section>
  );
}

function JsonLd() {
  const org = {
    "@context": "https://schema.org",
    "@type": "Organization",
    name: BRAND.productName,
    description: BRAND.oneLiner,
    url: siteUrl(),
    email: BRAND.contactEmail,
    founder: { "@type": "Person", name: FOUNDER.name, sameAs: FOUNDER.linkedin },
  };
  const software = {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: BRAND.productName,
    applicationCategory: "DeveloperApplication",
    operatingSystem: "Linux, macOS, Windows",
    description: BRAND.oneLiner,
    offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
  };
  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{ __html: JSON.stringify([org, software]) }}
    />
  );
}

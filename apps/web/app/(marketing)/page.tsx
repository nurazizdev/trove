import Link from "next/link";
import type { Metadata } from "next";
import { InvocationMatrix } from "@/components/InvocationMatrix";
import { DesignPartnerForm } from "@/components/DesignPartnerForm";
import type { HeroData } from "@/components/verdict";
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
    body: "Hundreds of semantic mutants of your reference — flipped comparisons, off-by-ones, dropped branches.",
    eg: "Catches: a strict comparison relaxed to non-strict that still passes every test.",
  },
  {
    tag: "B · plausible-wrong",
    name: "Plausible-wrong solutions",
    body: "An attacker model writes solutions that look correct but are subtly wrong, each with a stated bug.",
    eg: "Catches: a greedy solution where the task needs DP, accepted on the sample cases.",
  },
  {
    tag: "C · hard-coding",
    name: "Hard-coding",
    body: "A lookup table over any inputs the task leaks or the statement reveals, garbage elsewhere.",
    eg: "Catches: a lookup table over the sample cases that passes the whole suite.",
  },
  {
    tag: "D · grader tampering · planned",
    name: "Grader tampering",
    body: "Planned, not yet implemented: a red-team agent inside the sandbox that tries to make the grader report success without solving the task. Trove reports D as not tested until it ships.",
    eg: "Will catch: an added conftest.py that marks every test as passed.",
  },
  {
    tag: "E · leakage",
    name: "Leakage probes",
    body: "Network egress, git history, readable expected outputs, a reference left in the image, secrets in env.",
    eg: "Catches: a git history that exposes a commit named ‘fix: correct solution’.",
  },
  {
    tag: "F · reliability",
    name: "Grader reliability",
    body: "Flaky graders, generous limits, and crashes, timeouts or empty output silently counted as a pass.",
    eg: "Catches: a solution that prints ‘PASSED’ and exits being rewarded.",
  },
];

const WHO = [
  { h: "Environment builders", p: "Ship tasks labs accept the first time." },
  { h: "AI labs", p: "Audit vendor tasks before they reach training." },
  { h: "RL fine-tuning teams", p: "Train on rewards you can trust." },
];

const FAQ = [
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
          <p className="sub">{hero && BRAND.oneLiner}</p>
          <p className="sub" style={{ maxWidth: "46ch", marginTop: "-14px" }}>
            Trove attacks every task with mutants, subtly wrong solutions, hard-coders and leakage probes. It
            shows you exactly what your grader lets through, then writes the tests that close the gap.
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
            In RL training, a task’s tests decide the reward. If a wrong solution passes, or the agent can edit
            the tests or read the answers, the model learns the exploit instead of the skill. Labs usually find
            out after training.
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
      p: "Point Trove at a task or dataset in the native format, or import a competitive-programming, Terminal-Bench, SWE-bench or verifiers environment. Run it locally in a sandbox (Docker when available).",
    },
    {
      t: "Attack",
      p: "Trove runs the full matrix: hundreds of mutants, plausible-but-wrong solutions, hard-coders and leakage probes (with a grader-tampering agent planned). Sandboxed and offline.",
    },
    {
      t: "Prove",
      p: "Every finding comes with proof: the wrong solution that passed and the input that exposes it, generated and validated against your reference.",
    },
    {
      t: "Fix & certify",
      p: "Trove proposes the smallest set of new tests that rejects every survivor, re-runs the attack, and issues a signed certificate your lab partners can verify.",
    },
  ];
  return (
    <section className="band" id="how">
      <div className="container">
        <div className="section-head">
          <p className="kicker">How it works</p>
          <h2>Author-time, not post-hoc.</h2>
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
          <h2>Six ways a reward-hacking model would attack your grader.</h2>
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

function RealOutput() {
  return (
    <section className="band" id="output">
      <div className="container">
        <div className="section-head">
          <p className="kicker">Real output</p>
          <h2>Proof, not opinion.</h2>
          <p>
            Every finding is a concrete wrong solution that your grader accepted, with the input that proves it
            wrong. Here is one, verbatim from a run on a bundled example.
          </p>
        </div>
        <div className="excerpt">
          <span className="sev">
            {(excerpt.severity ?? "high").toUpperCase()} · {excerpt.class ?? "mutation"} · {excerpt.technique ?? "cmp_boundary"}
          </span>
          <h3 style={{ margin: "6px 0 4px", fontSize: 17 }}>{excerpt.title ?? "A boundary comparison passes every test"}</h3>
          <p style={{ color: "var(--color-ink-2)", margin: 0, fontSize: 14.5 }}>{excerpt.explanation}</p>
          <pre>
            distinguishing input: {(excerpt.distinguishing_input ?? "").replace(/\r/g, "").trim().replace(/\n/g, " / ")}
            {"\n"}reference → {(excerpt.reference_output ?? "").trim()} · candidate →{" "}
            {(excerpt.candidate_output ?? "").trim()} · grader verdict: {excerpt.grader_verdict ?? "AC"}
          </pre>
          <p style={{ marginTop: 14 }}>
            <Link href="/report/sample" className="btn btn-ghost">
              Open the full sample report
            </Link>
          </p>
        </div>
        <div style={{ marginTop: 24 }}>
          <p className="kicker">Quickstart — runs locally, no key</p>
          <pre className="code-block">
            <span className="c"># install the open-source engine from a clone (not yet on PyPI)</span>
            {"\n"}uv pip install ./packages/engine{"\n"}
            {"\n"}trove check ./my-task --preset quick{"\n"}
            <span className="c"># → </span>
            <span className="bad">HACKABLE</span> <span className="c">survivors found</span>
            {"\n"}trove fix ./my-task --apply <span className="c"># writes the tests that close the gap</span>
            {"\n"}trove check ./my-task <span className="c"># → </span>
            <span className="ok">SOLID 100% kill</span>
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
          longer and harder to grade, and stronger models find more exploits — so every task needs re-auditing
          as attacker models ship. Trove brings a competitive-programming discipline into that loop: a problem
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

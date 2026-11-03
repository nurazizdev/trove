import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Test integrity for RL environments",
  description: "Why weak graders teach models to cheat, and what to do about it.",
  robots: { index: process.env.NEXT_PUBLIC_SHOW_DRAFT_POSTS === "true" },
};

export default function LaunchPost() {
  return (
    <section className="band">
      <div className="container prose">
        <p className="kicker">Blog · draft</p>
        <h1 style={{ fontSize: 32 }}>Test integrity for RL environments</h1>
        <div className="draft-banner">Draft — not yet published.</div>
        <p>
          In reinforcement-learning training, a task’s tests decide the reward. When a wrong solution can pass,
          or an agent can edit the tests or read the answers, the model learns the exploit instead of the skill.
          The industry calls this reward hacking, and it is the top quality concern for the teams building RL
          environments.
        </p>
        <p>
          The fix is a discipline competitive programming has used for decades: a problem does not go live until
          its tests reject every known wrong solution. Trove brings that discipline into the authoring loop —
          attacking each grader with mutants, plausible-wrong solutions, hard-coders and leakage probes (with a
          grader-tampering agent planned), proving every finding with a distinguishing input, and writing the
          tests that close the gap.
        </p>
        <p>The full post, with measured numbers from our audit, will be published after responsible disclosure.</p>
      </div>
    </section>
  );
}

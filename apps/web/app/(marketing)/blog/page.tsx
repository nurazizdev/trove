import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Blog", description: "Notes from the Trove team." };

const SHOW_DRAFTS = process.env.NODE_ENV !== "production" || process.env.NEXT_PUBLIC_SHOW_DRAFT_POSTS === "true";

const POSTS = [
  { slug: "launch", title: "Test integrity for RL environments", date: "draft", draft: true, blurb: "Why weak graders teach models to cheat, and what to do about it." },
];

export default function Blog() {
  const posts = POSTS.filter((p) => SHOW_DRAFTS || !p.draft);
  return (
    <section className="band">
      <div className="container prose">
        <p className="kicker">Blog</p>
        <h1 style={{ fontSize: 34 }}>Writing</h1>
        {posts.length === 0 && <p style={{ color: "var(--color-muted)" }}>No posts yet.</p>}
        <ul>
          {posts.map((p) => (
            <li key={p.slug}>
              <Link href={`/blog/${p.slug}`}>{p.title}</Link> {p.draft && <em style={{ color: "var(--color-muted)" }}>(draft)</em>}
              <div style={{ color: "var(--color-muted)", fontSize: 14 }}>{p.blurb}</div>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

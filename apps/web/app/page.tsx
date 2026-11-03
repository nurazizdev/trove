import { BRAND } from "@trove/brand";

export default function Home() {
  return (
    <main className="mx-auto max-w-2xl px-6 py-24">
      <p className="font-mono text-sm uppercase tracking-wide">{BRAND.eyebrow}</p>
      <h1 className="mt-4 text-4xl font-semibold">{BRAND.tagline}</h1>
      <p className="mt-6 text-lg">{BRAND.oneLiner}</p>
    </main>
  );
}

import { loadCertificate, publishedKeys } from "@/lib/server/certs";
import { verifyCertificate } from "@/lib/server/verify-cert";

export const runtime = "nodejs";

// SVG badge for a certificate. Shows the audit verdict (not a bare "verified"), coloured by it, and
// only when the signature checks out.
export async function GET(_req: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const cert = await loadCertificate(id);
  const keys = await publishedKeys();
  const ok = cert ? verifyCertificate(cert, keys.keys?.[0]).valid : false;
  const verdicts = ((cert?.payload?.result as { verdicts?: Record<string, number> })?.verdicts) ?? {};
  const topVerdict = Object.keys(verdicts)[0] ?? "audited";
  const status = ok ? topVerdict.toLowerCase() : "unverified";
  const color = !ok ? "#5b6576" : topVerdict === "SOLID" ? "#1a7f37" : topVerdict === "HACKABLE" ? "#cf222e" : "#9a6700";
  const label = "trove";
  const lw = 44;
  const sw = status.length * 7 + 16;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${lw + sw}" height="20" role="img" aria-label="${label}: ${status}">
  <rect width="${lw + sw}" height="20" rx="3" fill="#24292f"/>
  <rect x="${lw}" width="${sw}" height="20" rx="3" fill="${color}"/>
  <g fill="#fff" text-anchor="middle" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11">
    <text x="${lw / 2}" y="14">${label}</text>
    <text x="${lw + sw / 2}" y="14">${status}</text>
  </g>
</svg>`;
  return new Response(svg, { headers: { "content-type": "image/svg+xml", "cache-control": "public, max-age=300" } });
}

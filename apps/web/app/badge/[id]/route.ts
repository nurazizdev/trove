import demoCert from "@/lib/demo/certificate.json";
import keys from "@/lib/demo/trove-keys.json";
import { verifyCertificate, type Certificate, type CertJwk } from "@/lib/server/verify-cert";

// SVG badge for a certificate: green "verified" when the signature checks out, else grey.
export async function GET(_req: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const cert = id === (demoCert as Certificate).payload.public_id ? (demoCert as Certificate) : null;
  const valid = cert ? verifyCertificate(cert, keys.keys?.[0] as CertJwk).valid : false;
  const label = "trove";
  const status = valid ? "verified" : "unverified";
  const color = valid ? "#1a7f37" : "#5b6576";
  const lw = 44;
  const sw = status.length * 7 + 16;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${lw + sw}" height="20" role="img" aria-label="${label}: ${status}">
  <linearGradient id="s" x2="0" y2="100%"><stop offset="0" stop-color="#bbb" stop-opacity=".1"/><stop offset="1" stop-opacity=".1"/></linearGradient>
  <rect width="${lw + sw}" height="20" rx="3" fill="#24292f"/>
  <rect x="${lw}" width="${sw}" height="20" rx="3" fill="${color}"/>
  <rect width="${lw + sw}" height="20" rx="3" fill="url(#s)"/>
  <g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">
    <text x="${lw / 2}" y="14">${label}</text>
    <text x="${lw + sw / 2}" y="14">${status}</text>
  </g>
</svg>`;
  return new Response(svg, {
    headers: { "content-type": "image/svg+xml", "cache-control": "public, max-age=600" },
  });
}

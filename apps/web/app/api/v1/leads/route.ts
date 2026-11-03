import { NextResponse } from "next/server";
import { rateLimit, storeLead, validateLead, type LeadInput } from "@/lib/server/leads";
import { sendMail } from "@/lib/server/mail";

export const runtime = "nodejs";

function clientIp(req: Request): string {
  const fwd = req.headers.get("x-forwarded-for");
  if (fwd) return fwd.split(",")[0]!.trim();
  return req.headers.get("x-real-ip") || "local";
}

export async function POST(req: Request) {
  const ip = clientIp(req);
  if (!rateLimit(ip)) {
    return NextResponse.json({ error: "Too many requests. Please try again shortly." }, { status: 429 });
  }
  let body: LeadInput;
  try {
    body = (await req.json()) as LeadInput;
  } catch {
    return NextResponse.json({ error: "Invalid request body." }, { status: 400 });
  }
  const result = validateLead(body);
  if (!result.ok) {
    // A honeypot rejection returns 200 so bots learn nothing.
    if (result.error === "rejected") return NextResponse.json({ ok: true });
    return NextResponse.json({ error: result.error }, { status: 422 });
  }
  const stamp = new Date().toISOString();
  const lead = result.lead;
  try {
    await storeLead(lead, stamp);
  } catch (err) {
    console.error("[leads] store failed", err);
    return NextResponse.json({ error: "Could not record your request. Please email us." }, { status: 500 });
  }
  const notify = process.env.LEAD_NOTIFICATION_EMAIL || "nuraziz@uchicago.edu";
  await sendMail({
    to: notify,
    subject: `New design-partner request: ${lead.company || lead.name}`,
    text:
      `Name: ${lead.name}\nEmail: ${lead.email}\nCompany: ${lead.company}\n` +
      `Builds: ${lead.builds}\nTasks/month: ${lead.tasksPerMonth}\nFormats: ${lead.formats.join(", ")}\n` +
      `Source: ${lead.source}\n\n${lead.message}\n`,
  });
  return NextResponse.json({ ok: true });
}

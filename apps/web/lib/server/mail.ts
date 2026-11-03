import { mkdir, appendFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { dataDir } from "./paths";

export interface Mail {
  to: string;
  subject: string;
  text: string;
}

/** Send mail. Locally (no RESEND_API_KEY) this writes to .data/mail/ and the console; in production
 *  with a key it would call Resend. Never throws into the request path. */
export async function sendMail(mail: Mail): Promise<void> {
  const key = process.env.RESEND_API_KEY?.trim();
  if (key) {
    try {
      const res = await fetch("https://api.resend.com/emails", {
        method: "POST",
        headers: { authorization: `Bearer ${key}`, "content-type": "application/json" },
        body: JSON.stringify({
          from: process.env.MAIL_FROM || "Trove <noreply@example.com>",
          to: [mail.to],
          subject: mail.subject,
          text: mail.text,
        }),
      });
      if (!res.ok) console.error(`[mail] Resend failed: ${res.status}`);
      return;
    } catch (err) {
      console.error(`[mail] Resend error`, err);
      return;
    }
  }
  const dir = path.join(dataDir(), "mail");
  try {
    await mkdir(dir, { recursive: true });
    const stamp = new Date().toISOString().replace(/[:.]/g, "-");
    const body = `To: ${mail.to}\nSubject: ${mail.subject}\n\n${mail.text}\n`;
    await writeFile(path.join(dir, `${stamp}.txt`), body, "utf8");
  } catch (err) {
    console.error("[mail] could not write mail log", err);
  }
  console.log(`[mail] (dev) to=${mail.to} subject="${mail.subject}"`);
  void appendFile;
}

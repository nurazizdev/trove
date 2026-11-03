"use client";

import { useState } from "react";
import { BRAND } from "@/lib/brand";
import { track } from "@/lib/analytics";

const BUILDS = ["RL environments", "coding data", "evals", "RL fine-tuning", "AI lab", "other"];
const VOLUMES = ["< 100", "100–1,000", "1,000–10,000", "10,000+", "not sure yet"];
const FORMATS = ["native", "competitive-programming", "SWE-bench", "Terminal-Bench / Harbor", "verifiers", "other"];

export function DesignPartnerForm() {
  const [status, setStatus] = useState<"idle" | "sending" | "done" | "error">("idle");
  const [message, setMessage] = useState("");

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    const payload = {
      name: String(data.get("name") || ""),
      email: String(data.get("email") || ""),
      company: String(data.get("company") || ""),
      builds: String(data.get("builds") || ""),
      tasksPerMonth: String(data.get("tasksPerMonth") || ""),
      formats: data.getAll("formats").map(String),
      message: String(data.get("message") || ""),
      website: String(data.get("website") || ""), // honeypot
      source: "landing",
    };
    setStatus("sending");
    track("form_submit");
    try {
      const res = await fetch("/api/v1/leads", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        setMessage(body.error || "Something went wrong. Please email us directly.");
        setStatus("error");
        return;
      }
      setStatus("done");
    } catch {
      setMessage("Network error. Please email us directly.");
      setStatus("error");
    }
  }

  if (status === "done") {
    return (
      <div className="form-success" role="status">
        <strong>Thanks — we’ll be in touch.</strong>
        <p style={{ margin: "8px 0 0", color: "var(--color-ink-2)" }}>
          We’ll reply from <span className="mono">{BRAND.contactEmail}</span> to set up your free integrity audit.
          In the meantime, try the CLI locally — the quickstart is above.
        </p>
      </div>
    );
  }

  return (
    <form className="form-card" onSubmit={onSubmit} onFocus={() => track("form_start")} noValidate>
      <div className="form-row">
        <div className="field">
          <label htmlFor="dp-name">Name</label>
          <input id="dp-name" name="name" required autoComplete="name" />
        </div>
        <div className="field">
          <label htmlFor="dp-email">Work email</label>
          <input id="dp-email" name="email" type="email" required autoComplete="email" />
        </div>
      </div>
      <div className="form-row">
        <div className="field">
          <label htmlFor="dp-company">Company</label>
          <input id="dp-company" name="company" autoComplete="organization" />
        </div>
        <div className="field">
          <label htmlFor="dp-builds">What you build</label>
          <select id="dp-builds" name="builds" defaultValue="">
            <option value="" disabled>
              Select…
            </option>
            {BUILDS.map((b) => (
              <option key={b} value={b}>
                {b}
              </option>
            ))}
          </select>
        </div>
      </div>
      <div className="form-row">
        <div className="field">
          <label htmlFor="dp-volume">Tasks per month</label>
          <select id="dp-volume" name="tasksPerMonth" defaultValue="">
            <option value="" disabled>
              Select…
            </option>
            {VOLUMES.map((v) => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
          </select>
        </div>
        <fieldset className="field" style={{ border: 0, padding: 0, margin: 0 }}>
          <legend style={{ fontSize: 13.5, fontWeight: 600, padding: 0 }}>Formats</legend>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "8px 14px", marginTop: 4 }}>
            {FORMATS.map((f) => (
              <label key={f} style={{ display: "inline-flex", gap: 6, fontSize: 13.5, fontWeight: 400 }}>
                <input type="checkbox" name="formats" value={f} /> {f}
              </label>
            ))}
          </div>
        </fieldset>
      </div>
      <div className="field">
        <label htmlFor="dp-message">Anything we should know?</label>
        <textarea id="dp-message" name="message" />
      </div>
      {/* Honeypot: real people leave this empty. */}
      <input className="hp" name="website" tabIndex={-1} autoComplete="off" aria-hidden="true" />
      <button type="submit" className="btn btn-primary" disabled={status === "sending"}>
        {status === "sending" ? "Sending…" : "Request a free audit"}
      </button>
      {status === "error" && (
        <p className="form-note" role="alert" style={{ color: "var(--color-wa)" }}>
          {message}
        </p>
      )}
      <p className="form-note">
        Free integrity audit for our first design partners. Or email{" "}
        <a href={`mailto:${BRAND.contactEmail}`} style={{ color: "var(--color-accent)" }}>
          {BRAND.contactEmail}
        </a>
        .
      </p>
    </form>
  );
}

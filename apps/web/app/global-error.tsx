"use client";

export default function GlobalError({ reset }: { error: unknown; reset: () => void }) {
  return (
    <html lang="en">
      <body style={{ fontFamily: "system-ui, sans-serif", display: "grid", placeItems: "center", minHeight: "100vh", margin: 0, background: "#0b0e13", color: "#e9eef5" }}>
        <main style={{ textAlign: "center", padding: 24 }}>
          <p style={{ fontFamily: "ui-monospace, monospace", color: "#d29922", textTransform: "uppercase", letterSpacing: "0.08em", fontSize: 12 }}>RE · 500</p>
          <h1 style={{ fontSize: 36, margin: "8px 0" }}>Runtime error.</h1>
          <p style={{ color: "#8893a3" }}>Something crashed on our side. Try again.</p>
          <button onClick={reset} style={{ marginTop: 20, padding: "10px 18px", borderRadius: 8, border: "1px solid #323c4a", background: "#6b8afd", color: "#0b0e13", fontWeight: 600, cursor: "pointer" }}>
            Retry
          </button>
        </main>
      </body>
    </html>
  );
}

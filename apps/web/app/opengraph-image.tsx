import { ImageResponse } from "next/og";

export const runtime = "nodejs";
export const alt = "Trove — test integrity for RL environments";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OgImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          background: "#0b0e13",
          color: "#e9eef5",
          padding: 72,
          fontFamily: "sans-serif",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
          <div style={{ display: "flex", gap: 6 }}>
            {[0, 1, 2].map((r) => (
              <div key={r} style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                {[0, 1, 2].map((c) => (
                  <div
                    key={c}
                    style={{
                      width: 26,
                      height: 26,
                      borderRadius: 5,
                      background: r === 1 && c === 2 ? "#f85149" : "#6b8afd",
                    }}
                  />
                ))}
              </div>
            ))}
          </div>
          <div style={{ fontSize: 40, fontWeight: 800, letterSpacing: -1 }}>Trove</div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div style={{ fontSize: 60, fontWeight: 800, letterSpacing: -2, lineHeight: 1.05, maxWidth: 900 }}>
            Find the reward hacks before your model does.
          </div>
          <div style={{ fontSize: 28, color: "#8893a3" }}>Test integrity for RL environments</div>
        </div>
        <div style={{ fontSize: 22, color: "#6b8afd", fontFamily: "monospace" }}>AC · WA · TLE · RE · TAMPER · LEAK</div>
      </div>
    ),
    { ...size },
  );
}

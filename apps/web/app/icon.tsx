import { ImageResponse } from "next/og";

export const runtime = "nodejs";
export const size = { width: 32, height: 32 };
export const contentType = "image/png";

export default function Icon() {
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", background: "#0b0e13", display: "flex", padding: 4, gap: 2 }}>
        {[0, 1, 2].map((r) => (
          <div key={r} style={{ display: "flex", flexDirection: "column", gap: 2, flex: 1 }}>
            {[0, 1, 2].map((c) => (
              <div key={c} style={{ flex: 1, borderRadius: 1.5, background: r === 1 && c === 2 ? "#f85149" : "#6b8afd" }} />
            ))}
          </div>
        ))}
      </div>
    ),
    { ...size },
  );
}

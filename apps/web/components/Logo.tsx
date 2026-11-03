// The Trove mark: a 3×3 matrix glyph with one survivor cell (the reward hack) highlighted — the
// product's whole idea in one icon. Pure SVG, inherits color.
export function LogoMark({ size = 22 }: { size?: number }) {
  const g = Math.round(size / 3.4);
  const gap = Math.round(size / 10);
  return (
    <svg width={size} height={size} viewBox="0 0 34 34" aria-hidden="true" fill="none">
      {[0, 1, 2].map((r) =>
        [0, 1, 2].map((c) => {
          const survivor = r === 1 && c === 2;
          return (
            <rect
              key={`${r}-${c}`}
              x={c * (g + gap) + 2}
              y={r * (g + gap) + 2}
              width={g}
              height={g}
              rx="2.5"
              fill={survivor ? "var(--color-wa, #cf222e)" : "currentColor"}
              opacity={survivor ? 1 : 0.9}
            />
          );
        }),
      )}
    </svg>
  );
}

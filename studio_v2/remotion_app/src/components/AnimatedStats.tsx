import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface StatItem {
  label: string;
  value: string;
}

export const AnimatedStats: React.FC<{ stats: StatItem[]; accentHex: string }> = ({ stats, accentHex }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 24, width: "82%" }}>
      {stats.map((s, idx) => {
        const delay = 25 + idx * 14;
        const p = spring({ frame: Math.max(0, frame - delay), fps, config: { damping: 16, stiffness: 110 } });
        return (
          <div
            key={s.label}
            style={{
              background: "rgba(34,23,16,0.92)",
              border: `3px solid ${accentHex}`,
              borderRadius: 20,
              padding: "24px 36px",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              transform: `translateX(${(1 - p) * 60}px)`,
              opacity: p,
            }}
          >
            <span style={{ color: "#f8f1e0", fontSize: 34, fontWeight: 600 }}>{s.label}</span>
            <span style={{ color: accentHex, fontSize: 56, fontWeight: 900 }}>{s.value}</span>
          </div>
        );
      })}
    </div>
  );
};

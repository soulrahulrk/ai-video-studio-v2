import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export const KineticTitle: React.FC<{ title: string; subtitle: string; accentHex: string }> = ({
  title,
  subtitle,
  accentHex,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 120 } });
  const subOp = interpolate(frame, [12, 28], [0, 1], { extrapolateRight: "clamp" });

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        transform: `translateY(${(1 - enter) * 40}px) scale(${0.92 + 0.08 * enter})`,
        opacity: enter,
      }}
    >
      <div
        style={{
          fontSize: 82,
          fontWeight: 800,
          color: accentHex,
          textAlign: "center",
          letterSpacing: -1,
        }}
      >
        {title}
      </div>
      <div style={{ fontSize: 44, fontWeight: 600, color: "#f8f1e0", opacity: subOp, marginTop: 14 }}>
        {subtitle}
      </div>
    </div>
  );
};

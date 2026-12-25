import React from "react";
import { AbsoluteFill } from "remotion";
import { AnimatedStats, StatItem } from "./AnimatedStats";
import { KineticTitle } from "./KineticTitle";

export interface SocialReelProps {
  title: string;
  subtitle: string;
  accentHex: string;
  stats: StatItem[];
}

export const SocialReelTemplate: React.FC<SocialReelProps> = ({ title, subtitle, accentHex, stats }) => {
  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 50% 35%, #4a3422 0%, #261a12 58%, #0e0a07 100%)",
        justifyContent: "center",
        alignItems: "center",
        gap: 64,
        fontFamily: "'Nirmala UI', 'Segoe UI', sans-serif",
      }}
    >
      <KineticTitle title={title} subtitle={subtitle} accentHex={accentHex} />
      <AnimatedStats stats={stats} accentHex={accentHex} />
    </AbsoluteFill>
  );
};

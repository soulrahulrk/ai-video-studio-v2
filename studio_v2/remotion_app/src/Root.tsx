import React from "react";
import { Composition } from "remotion";
import { SocialReelTemplate, SocialReelProps } from "./components/SocialReelTemplate";

const defaultProps: SocialReelProps = {
  title: "हरियाणा का किसान",
  subtitle: "मिट्टी का असली हीरो",
  accentHex: "#f5be38",
  stats: [
    { label: "देश की धरती", value: "1.4%" },
    { label: "केंद्रीय अन्न भंडार", value: "~14%" },
    { label: "गेहूँ योगदान", value: "20–30%" },
  ],
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="SocialReel"
        component={SocialReelTemplate}
        durationInFrames={300}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={defaultProps}
      />
      <Composition
        id="LandscapePromo"
        component={SocialReelTemplate}
        durationInFrames={300}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={defaultProps}
      />
    </>
  );
};

import { makeScene2D, Circle, Txt } from "@motion-canvas/2d";
import { createRef, all, easeInOutCubic } from "@motion-canvas/core";

export default makeScene2D(function* (view) {
  const orb = createRef<Circle>();
  const label = createRef<Txt>();
  view.add(
    <>
      <Circle ref={orb} size={180} fill="#f5be38" scale={0.4} opacity={0} />
      <Txt ref={label} text="Studio V2 — Motion Canvas" y={180} fill="#f8f1e0" fontSize={44} opacity={0} />
    </>
  );
  yield* all(
    orb().scale(1, 0.9, easeInOutCubic),
    orb().opacity(1, 0.6),
    label().opacity(1, 0.9)
  );
  yield* orb().scale(1.15, 0.8, easeInOutCubic);
});

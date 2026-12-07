import { useEffect, useState } from "react";

// The sheet is 2x2: idle, low wave, high wave, high wave alternate.
const POSITIONS = ["0% 0%", "100% 0%", "0% 100%", "100% 100%"];
const WAVE = [0, 1, 2, 3, 2, 1, 0];
const FRAME_MS = 170;

/**
 * The guide character. Waves once when `active` turns true, then holds the
 * idle frame until the component is activated again.
 */
export default function GuideAvatar({ active = true, className = "" }) {
  const [frame, setFrame] = useState(0);

  useEffect(() => {
    setFrame(0);
    if (!active) return undefined;

    let index = 0;
    const timer = window.setInterval(() => {
      index += 1;
      if (index >= WAVE.length) {
        window.clearInterval(timer);
        setFrame(0);
        return;
      }
      setFrame(WAVE[index]);
    }, FRAME_MS);

    return () => window.clearInterval(timer);
  }, [active]);

  return (
    <span
      role="img"
      aria-label="AeroNexus guide"
      data-frame={frame}
      className={`inline-block shrink-0 bg-no-repeat ${className}`}
      style={{
        backgroundImage: "url(/guide-sprite.png)",
        backgroundSize: "200% 200%",
        backgroundPosition: POSITIONS[frame],
      }}
    />
  );
}

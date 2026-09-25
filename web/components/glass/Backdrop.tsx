"use client";

import { useEffect } from "react";

/**
 * The colourful, slowly drifting backdrop that gives the glass something to refract,
 * plus the SVG displacement filter used for real lensing on Chromium.
 */
export function Backdrop() {
  useEffect(() => {
    // backdrop-filter: url(#…) only works in Chromium; enable lensing there only.
    const chromium = /Chrome\//.test(navigator.userAgent);
    const reduced = window.matchMedia("(prefers-reduced-transparency: reduce)").matches;
    if (chromium && !reduced) document.documentElement.dataset.lens = "on";
  }, []);

  return (
    <>
      <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
        <div
          className="backdrop-blob"
          style={{ width: "48vw", height: "48vw", left: "-10vw", top: "-14vw", background: "var(--blob-1)",
            animation: "drift-a 26s ease-in-out infinite" }}
        />
        <div
          className="backdrop-blob"
          style={{ width: "42vw", height: "42vw", right: "-8vw", top: "-6vw", background: "var(--blob-3)",
            animation: "drift-b 32s ease-in-out infinite" }}
        />
        <div
          className="backdrop-blob"
          style={{ width: "46vw", height: "46vw", left: "22vw", bottom: "-22vw", background: "var(--blob-2)",
            animation: "drift-c 29s ease-in-out infinite" }}
        />
        <div
          className="backdrop-blob"
          style={{ width: "30vw", height: "30vw", right: "4vw", bottom: "-6vw", background: "var(--blob-4)",
            animation: "drift-a 35s ease-in-out infinite reverse" }}
        />
        {/* Fine grain keeps large gradients from banding. */}
        <div
          className="absolute inset-0 opacity-[0.06] mix-blend-overlay"
          style={{
            backgroundImage:
              "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E\")",
          }}
        />
      </div>
      <svg aria-hidden width="0" height="0" className="absolute">
        <filter id="liquid-lens" x="0%" y="0%" width="100%" height="100%" colorInterpolationFilters="sRGB">
          <feTurbulence type="fractalNoise" baseFrequency="0.008 0.012" numOctaves="2" seed="7" result="noise" />
          <feGaussianBlur in="noise" stdDeviation="2" result="soft" />
          <feDisplacementMap in="SourceGraphic" in2="soft" scale="38" xChannelSelector="R" yChannelSelector="G" />
        </filter>
      </svg>
    </>
  );
}

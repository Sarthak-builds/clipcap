"use client";

import { useEffect, useRef, useState } from "react";
import type { Caption } from "../api/types";
import { activeSegment, activeWordId, overlayStyle } from "../lib/overlay";

interface Props {
  src: string;
  caption: Caption;
  onTime: (t: number) => void;
  time: number;
}

/** Video + caption overlay. The overlay reads `caption.styles`, the same data the render reads. */
export function Player({ src, caption, onTime, time }: Props) {
  const ref = useRef<HTMLVideoElement>(null);
  const [height, setHeight] = useState(0);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const obs = new ResizeObserver(() => setHeight(el.clientHeight));
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  const seg = activeSegment(caption, time);
  const style = seg ? overlayStyle(caption, seg, height) : undefined;
  const nowId = seg ? activeWordId(seg, time) : undefined;

  return (
    <div className="stage">
      {/* biome-ignore lint/a11y/useMediaCaption: captions are drawn by the overlay from Caption JSON */}
      <video
        ref={ref}
        src={src}
        controls
        preload="metadata"
        onTimeUpdate={(e) => onTime(e.currentTarget.currentTime)}
        onSeeked={(e) => onTime(e.currentTarget.currentTime)}
        onError={() => setFailed(true)}
        aria-label="Video preview"
      />
      {failed ? (
        <div className="stage__msg" role="alert">
          The video could not load. Check that the API serves the file, then reload the page.
        </div>
      ) : null}
      {seg && style ? (
        <div className={`overlay overlay--${style.position}`} aria-hidden="true">
          <span
            className="overlay__text"
            style={{
              fontFamily: style.fontFamily,
              fontSize: style.fontSizePx,
              color: style.color,
              background: style.background ?? undefined,
              WebkitTextStroke: `${Math.max(1, style.fontSizePx / 16)}px ${style.outline}`,
              paintOrder: "stroke fill",
            }}
          >
            {seg.words.map((w) => (
              <span
                key={w.id}
                style={{ color: style.highlight && w.id === nowId ? style.highlight : undefined }}
              >
                {w.text}{" "}
              </span>
            ))}
          </span>
        </div>
      ) : null}
    </div>
  );
}

import React, { useEffect, useState } from "react";

export default function Typewriter({ text, speed = 12, onDone }) {
  const [idx, setIdx] = useState(0);
  useEffect(() => {
    if (!text) return;
    setIdx(0);
    const t = setInterval(() => {
      setIdx((i) => {
        if (i >= text.length) {
          clearInterval(t);
          onDone?.();
          return i;
        }
        return i + 1;
      });
    }, Math.max(5, 1000 / speed));
    return () => clearInterval(t);
  }, [text, speed, onDone]);

  return <span>{text?.slice(0, idx)}</span>;
}

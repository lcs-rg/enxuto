import { useEffect, useRef, useState } from "react";

/**
 * Rolling numbers (320ms ease-out): anima brevemente valores numéricos ao mudarem,
 * sempre pousa no número final exato, é interrompível e respeita prefers-reduced-motion.
 */
export function useAnimatedNumber(target: number, durationMs = 320): number {
  const [displayValue, setDisplayValue] = useState(target);
  const previousRef = useRef(target);

  useEffect(() => {
    const startValue = previousRef.current;
    if (startValue === target) {
      setDisplayValue(target);
      return;
    }

    const reducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (reducedMotion || durationMs <= 0) {
      previousRef.current = target;
      setDisplayValue(target);
      return;
    }

    let rafId = 0;
    const startTime = performance.now();

    const tick = (now: number) => {
      const elapsed = now - startTime;
      const progress = Math.min(1, elapsed / durationMs);
      // Ease-out cúbico: desacelera suavemente e assenta no valor exato
      const eased = 1 - Math.pow(1 - progress, 3);
      const current = startValue + (target - startValue) * eased;

      if (progress < 1) {
        setDisplayValue(current);
        rafId = requestAnimationFrame(tick);
      } else {
        previousRef.current = target;
        setDisplayValue(target);
      }
    };

    rafId = requestAnimationFrame(tick);

    return () => {
      cancelAnimationFrame(rafId);
      previousRef.current = target;
    };
  }, [target, durationMs]);

  return displayValue;
}

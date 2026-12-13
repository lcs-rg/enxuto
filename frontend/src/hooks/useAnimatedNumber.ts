import { useEffect, useRef, useState } from "react";

/**
 * Contagem curta (120ms ease-out exponencial): assenta rápido no valor final exato,
 * evita números intermediários enganosos quando sai de zero (ex.: 68% antes de 75%)
 * e respeita prefers-reduced-motion mostrando o valor final direto.
 */
export function useAnimatedNumber(target: number, durationMs = 120): number {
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

    /* Sem animação em prefers-reduced-motion ou ao sair de 0/chegar em 0 (carregamento inicial ou Portão RAG) */
    if (reducedMotion || durationMs <= 0 || startValue === 0 || target === 0) {
      previousRef.current = target;
      setDisplayValue(target);
      return;
    }

    let rafId = 0;
    const startTime = performance.now();

    const tick = (now: number) => {
      const elapsed = now - startTime;
      const progress = Math.min(1, elapsed / durationMs);
      // Ease-out exponencial curto: converge imediatamente e trava no valor final exato
      const eased = progress >= 0.9 ? 1 : 1 - Math.pow(2, -10 * progress);
      const current = startValue + (target - startValue) * eased;

      if (eased < 1) {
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

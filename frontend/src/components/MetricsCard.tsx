import { memo } from "react";

import { useAnimatedNumber } from "../hooks/useAnimatedNumber";
import type { ModeResult } from "../types";

interface MetricsCardProps {
  label: string;
  variant: "verboso" | "enxuto";
  metrics: ModeResult;
  showSkeleton: boolean;
}

const ALERT_ICON = (
  <svg
    className="h-3.5 w-3.5 shrink-0"
    viewBox="0 0 20 20"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.75"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    <path d="M10 3.2 17 16H3L10 3.2Z" />
    <path d="M10 8.5v3.5m0 2.2h.01" />
  </svg>
);

export const MetricsCard = memo(function MetricsCard({
  label,
  variant,
  metrics,
  showSkeleton,
}: MetricsCardProps) {
  const isVerboso = variant === "verboso";
  const highCost = !showSkeleton && isVerboso && metrics.mensagens.length > 1;

  const animatedUsd = useAnimatedNumber(metrics.custo_usd);
  const animatedBrl = useAnimatedNumber(metrics.custo_brl);
  const animatedTokens = useAnimatedNumber(metrics.tokens_estimados);

  return (
    <div
      className={[
        "rounded-2xl border bg-white p-4",
        highCost ? "border-red-200/90" : "border-neutral-200",
      ].join(" ")}
    >
      <div className="mb-2.5 flex items-center justify-between gap-2">
        <span className="text-xs font-bold uppercase tracking-wider text-neutral-800">
          Métricas · {label}
        </span>
        {highCost ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-semibold text-red-700">
            {ALERT_ICON}
            Custo multiplicado
          </span>
        ) : null}
      </div>

      <dl className="grid grid-cols-3 gap-2.5 tabular-nums">
        <div className="rounded-xl bg-surface-canvas px-3 py-2.5">
          <dt className="text-xs font-semibold text-neutral-800">Mensagens</dt>
          <dd
            className={[
              "mt-0.5 text-2xl font-bold",
              showSkeleton
                ? "text-neutral-500"
                : highCost
                  ? "text-red-700"
                  : "text-blip-night",
            ].join(" ")}
          >
            {showSkeleton ? "—" : metrics.mensagens.length}
          </dd>
        </div>

        <div className="rounded-xl bg-surface-canvas px-3 py-2.5">
          <dt className="text-xs font-semibold text-neutral-800">Custo Meta</dt>
          <dd
            className={[
              "mt-0.5 text-lg sm:text-xl font-bold",
              showSkeleton
                ? "text-neutral-500"
                : highCost
                  ? "text-red-700"
                  : "text-blip-dark",
            ].join(" ")}
          >
            {showSkeleton ? "—" : `US$\u00A0${animatedUsd.toFixed(4).replace(".", ",")}`}
          </dd>
          <p className="text-xs font-semibold text-neutral-800">
            {showSkeleton
              ? "calculando..."
              : `R$\u00A0${animatedBrl.toFixed(4).replace(".", ",")}`}
          </p>
        </div>

        <div className="rounded-xl bg-surface-canvas px-3 py-2.5">
          <dt className="text-xs font-semibold text-neutral-800">Tokens LLM (est.)</dt>
          <dd className="mt-0.5 text-2xl font-bold text-ink-primary">
            {showSkeleton ? "—" : Math.round(animatedTokens)}
          </dd>
        </div>
      </dl>
    </div>
  );
});

import { useAnimatedNumber } from "../hooks/useAnimatedNumber";
import type { ModeResult } from "../types";

interface MetricsCardProps {
  label: string;
  variant: "verboso" | "enxuto";
  metrics: ModeResult;
  showSkeleton: boolean;
}

export function MetricsCard({ label, variant, metrics, showSkeleton }: MetricsCardProps) {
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
      <div className="mb-2.5 flex items-center justify-between">
        <span className="text-[11px] font-bold uppercase tracking-wider text-neutral-500">
          Métricas · {label}
        </span>
        {highCost && (
          <span className="rounded-full bg-red-50 px-2.5 py-0.5 text-[11px] font-semibold text-red-700">
            Custo multiplicado
          </span>
        )}
      </div>

      <dl className="grid grid-cols-3 gap-2.5 tabular-nums">
        <div className="rounded-xl bg-[#F5F5F5] px-3 py-2.5">
          <dt className="text-[11px] font-medium text-neutral-500">Mensagens</dt>
          <dd
            className={[
              "mt-0.5 text-2xl font-bold",
              showSkeleton
                ? "text-neutral-400"
                : highCost
                  ? "text-red-600"
                  : "text-blip-night",
            ].join(" ")}
          >
            {showSkeleton ? "—" : metrics.mensagens.length}
          </dd>
        </div>

        <div className="rounded-xl bg-[#F5F5F5] px-3 py-2.5">
          <dt className="text-[11px] font-medium text-neutral-500">Custo Meta</dt>
          <dd
            className={[
              "mt-0.5 text-lg sm:text-xl font-bold",
              showSkeleton
                ? "text-neutral-400"
                : highCost
                  ? "text-red-600"
                  : "text-blip-dark",
            ].join(" ")}
          >
            {showSkeleton ? "—" : `US$ ${animatedUsd.toFixed(4).replace(".", ",")}`}
          </dd>
          <p className="text-xs font-medium text-neutral-600">
            {showSkeleton ? "calculando..." : `R$ ${animatedBrl.toFixed(4).replace(".", ",")}`}
          </p>
        </div>

        <div className="rounded-xl bg-[#F5F5F5] px-3 py-2.5">
          <dt className="text-[11px] font-medium text-neutral-500">Tokens LLM (est.)</dt>
          <dd className="mt-0.5 text-2xl font-bold text-[#141414]">
            {showSkeleton ? "—" : Math.round(animatedTokens)}
          </dd>
        </div>
      </dl>
    </div>
  );
}

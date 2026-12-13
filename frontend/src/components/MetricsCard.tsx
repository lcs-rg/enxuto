import type { ModeResult } from "../types";

interface MetricsCardProps {
  label: string;
  variant: "verboso" | "enxuto";
  metrics: ModeResult;
}

export function MetricsCard({ label, variant, metrics }: MetricsCardProps) {
  const isVerboso = variant === "verboso";
  const highCost = isVerboso && metrics.mensagens.length > 1;

  return (
    <div
      className={[
        "rounded-2xl border bg-white p-4 shadow-xs",
        highCost ? "border-red-200" : "border-blip-light",
      ].join(" ")}
    >
      <div className="mb-3 flex items-center justify-between">
        <span className="text-xs font-bold uppercase tracking-wider text-neutral-500">
          Métricas · {label}
        </span>
        {highCost && (
          <span className="rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-semibold text-red-700">
            Custo multiplicado
          </span>
        )}
      </div>

      <dl className="grid grid-cols-3 gap-3 tabular-nums">
        <div className="rounded-xl bg-[#F5F5F5] p-3">
          <dt className="text-xs font-medium text-neutral-500">Mensagens</dt>
          <dd
            className={[
              "mt-1 text-2xl font-bold",
              highCost ? "text-red-600" : "text-blip-night",
            ].join(" ")}
          >
            {metrics.mensagens.length}
          </dd>
        </div>

        <div className="rounded-xl bg-[#F5F5F5] p-3">
          <dt className="text-xs font-medium text-neutral-500">Custo Meta</dt>
          <dd
            className={[
              "mt-1 text-xl font-bold",
              highCost ? "text-red-600" : "text-blip-dark",
            ].join(" ")}
          >
            US$ {metrics.custo_usd.toFixed(4).replace(".", ",")}
          </dd>
          <p className="text-xs font-medium text-neutral-600">
            R$ {metrics.custo_brl.toFixed(4).replace(".", ",")}
          </p>
        </div>

        <div className="rounded-xl bg-[#F5F5F5] p-3">
          <dt className="text-xs font-medium text-neutral-500">Tokens LLM (est.)</dt>
          <dd className="mt-1 text-2xl font-bold text-[#141414]">
            {metrics.tokens_estimados}
          </dd>
        </div>
      </dl>
    </div>
  );
}

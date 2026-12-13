import { useAnimatedNumber } from "../hooks/useAnimatedNumber";
import type { SavingsResult } from "../types";

interface SavingsBannerProps {
  encontrou: boolean;
  economia: SavingsResult;
  verbosoMsgs: number;
  enxutoMsgs: number;
  runId: number;
  showSkeleton: boolean;
}

export function SavingsBanner({
  encontrou,
  economia,
  verbosoMsgs,
  enxutoMsgs,
  runId,
  showSkeleton,
}: SavingsBannerProps) {
  const animatedPct = useAnimatedNumber(economia.percentual);
  const animatedUsd = useAnimatedNumber(economia.usd);
  const animatedBrl = useAnimatedNumber(economia.brl);

  if (showSkeleton) {
    return (
      <section className="rounded-2xl border border-neutral-200 bg-white px-6 py-4 flex items-center justify-between gap-4">
        <div className="space-y-2 flex-1">
          <div className="h-3 w-44 rounded bg-neutral-200 animate-skeleton" />
          <div className="h-6 w-80 max-w-full rounded bg-neutral-200 animate-skeleton" />
        </div>
        <div className="h-11 w-40 rounded-xl bg-neutral-200 animate-skeleton" />
      </section>
    );
  }

  if (!encontrou) {
    return (
      <section
        key={`rag-${runId}`}
        className="rounded-2xl bg-blip-night px-6 py-4 text-white shadow-sm flex flex-wrap items-center justify-between gap-4"
      >
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-blip-light">
            Portão RAG em ação
          </p>
          <p className="mt-0.5 text-lg font-bold">
            Pergunta fora de escopo bloqueada antes do LLM — custo de geração: 0 tokens
          </p>
        </div>
        <span className="rounded-full bg-white/15 px-4 py-1.5 text-sm font-semibold ring-1 ring-white/25">
          Resposta fixa segura
        </span>
      </section>
    );
  }

  /* Regra do pico e do fim + Von Restorff + Pulse to confirm (<400ms) */
  return (
    <section
      key={`savings-${runId}`}
      className="animate-confirm-pulse rounded-2xl border border-blip-mountain/30 bg-blip-mountain px-6 py-4 text-white shadow-sm flex flex-wrap items-center justify-between gap-4"
    >
      <div>
        <p className="text-xs font-bold uppercase tracking-wider text-white/85">
          Economia direta por atendimento (Modo Enxuto)
        </p>
        <p className="mt-0.5 text-2xl sm:text-[26px] font-extrabold tracking-tight tabular-nums">
          {Math.round(animatedPct)}% menos custo Meta ({enxutoMsgs} msg vs {verbosoMsgs} msgs)
        </p>
      </div>

      <div className="rounded-xl bg-black/15 px-4 py-2 text-right tabular-nums">
        <div className="text-xs text-white/85">Economia por pergunta</div>
        <div className="text-lg font-bold">
          US$ {animatedUsd.toFixed(4).replace(".", ",")} · R${" "}
          {animatedBrl.toFixed(4).replace(".", ",")}
        </div>
      </div>
    </section>
  );
}

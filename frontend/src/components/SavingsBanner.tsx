import { memo } from "react";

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

const CHECK_ICON = (
  <svg
    className="h-5 w-5 shrink-0"
    viewBox="0 0 20 20"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    <circle cx="10" cy="10" r="7.5" />
    <path d="m7 10.2 2 2 4-4.2" />
  </svg>
);

const SHIELD_ICON = (
  <svg
    className="h-5 w-5 shrink-0"
    viewBox="0 0 20 20"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.75"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    <path d="M10 2.5 16.5 5v4.8c0 3.7-2.6 6.8-6.5 7.7-3.9-.9-6.5-4-6.5-7.7V5L10 2.5Z" />
  </svg>
);

export const SavingsBanner = memo(function SavingsBanner({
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
      <section
        aria-label="Resumo de economia"
        aria-busy="true"
        className="rounded-2xl border border-neutral-200 bg-white px-6 py-4 flex items-center justify-between gap-4"
      >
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
        aria-label="Portão RAG em ação"
        className="rounded-2xl bg-blip-night px-6 py-4 text-white shadow-sm flex flex-wrap items-center justify-between gap-4"
      >
        <div className="flex items-start gap-3">
          <span className="mt-0.5 text-blip-light">{SHIELD_ICON}</span>
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-blip-light">
              Portão RAG em ação
            </p>
            <p className="mt-0.5 text-lg font-bold text-balance">
              Pergunta fora de escopo bloqueada antes do LLM — custo de geração: 0&nbsp;tokens
            </p>
          </div>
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
      aria-label="Resumo de economia"
      className="animate-confirm-pulse rounded-2xl bg-blip-mountain px-6 py-4 text-white shadow-sm flex flex-wrap items-center justify-between gap-4"
    >
      <div className="flex items-start gap-3">
        <span className="mt-1 text-white/95">{CHECK_ICON}</span>
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-white/95">
            Economia direta por atendimento (Modo Enxuto)
          </p>
          <p className="mt-0.5 text-2xl sm:text-[26px] font-extrabold tracking-tight tabular-nums text-balance">
            {Math.round(animatedPct)}% menos custo Meta ({enxutoMsgs}&nbsp;msg vs{" "}
            {verbosoMsgs}&nbsp;msgs)
          </p>
        </div>
      </div>

      <div className="rounded-xl bg-black/15 px-4 py-2 text-right tabular-nums">
        <div className="text-xs font-medium text-white/95">Economia por pergunta</div>
        <div className="text-lg font-bold">
          US$&nbsp;{animatedUsd.toFixed(4).replace(".", ",")} · R$&nbsp;
          {animatedBrl.toFixed(4).replace(".", ",")}
        </div>
      </div>
    </section>
  );
});

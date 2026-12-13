import type { SavingsResult } from "../types";

interface SavingsBannerProps {
  encontrou: boolean;
  economia: SavingsResult;
  verbosoMsgs: number;
  enxutoMsgs: number;
}

export function SavingsBanner({
  encontrou,
  economia,
  verbosoMsgs,
  enxutoMsgs,
}: SavingsBannerProps) {
  if (!encontrou) {
    return (
      <section className="rounded-2xl bg-blip-night px-6 py-4 text-white shadow-sm flex flex-wrap items-center justify-between gap-4">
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

  return (
    <section className="rounded-2xl border border-blip-mountain/30 bg-blip-mountain px-6 py-5 text-white shadow-sm flex flex-wrap items-center justify-between gap-4">
      <div>
        <p className="text-xs font-bold uppercase tracking-wider text-white/85">
          Economia direta por atendimento (Modo Enxuto)
        </p>
        <p className="mt-1 text-2xl font-extrabold tracking-tight tabular-nums">
          {economia.percentual.toFixed(0)}% menos custo Meta ({enxutoMsgs} msg vs {verbosoMsgs} msgs)
        </p>
      </div>

      <div className="flex items-center gap-4 tabular-nums">
        <div className="rounded-xl bg-black/15 px-4 py-2 text-right">
          <div className="text-xs text-white/80">Economia por pergunta</div>
          <div className="text-lg font-bold">
            US$ {economia.usd.toFixed(4).replace(".", ",")} · R${" "}
            {economia.brl.toFixed(4).replace(".", ",")}
          </div>
        </div>
      </div>
    </section>
  );
}

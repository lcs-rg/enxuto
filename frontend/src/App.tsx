import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";

import { ChatColumn } from "./components/ChatColumn";
import { MetricsCard } from "./components/MetricsCard";
import { ProviderBadge } from "./components/ProviderBadge";
import { QuestionChips } from "./components/QuestionChips";
import { SavingsBanner } from "./components/SavingsBanner";
import type { CompareResponse } from "./types";

const INITIAL_QUESTION =
  "Comprei um vestido e ficou grande, como faço a troca de tamanho?";

/* Limiar anti-flash: offline responde em ~15ms (nunca pisca skeleton); Groq (~1-2s) exibe progresso honesto */
const SKELETON_DELAY_MS = 180;

function formatNow(): string {
  return new Date().toLocaleTimeString("pt-BR", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function App() {
  const [question, setQuestion] = useState(INITIAL_QUESTION);
  const [pendingQuestion, setPendingQuestion] = useState(INITIAL_QUESTION);
  const [displayedQuestion, setDisplayedQuestion] = useState(INITIAL_QUESTION);
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [timestamp, setTimestamp] = useState<string>(formatNow());
  const [loading, setLoading] = useState(false);
  const [showSkeleton, setShowSkeleton] = useState(false);
  const [runId, setRunId] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [liveAnnouncement, setLiveAnnouncement] = useState("");

  const abortRef = useRef<AbortController | null>(null);
  const skeletonTimerRef = useRef<number | null>(null);

  function clearSkeletonTimer() {
    if (skeletonTimerRef.current !== null) {
      window.clearTimeout(skeletonTimerRef.current);
      skeletonTimerRef.current = null;
    }
  }

  async function runCompare(queryText: string) {
    const trimmed = queryText.trim();
    if (!trimmed) return;

    /* Movimento/fluxo interrompível: cancela requisição anterior em voo imediatamente */
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setLoading(true);
    setError(null);
    setPendingQuestion(trimmed);
    setTimestamp(formatNow());

    clearSkeletonTimer();
    skeletonTimerRef.current = window.setTimeout(() => {
      setShowSkeleton(true);
    }, SKELETON_DELAY_MS);

    try {
      const response = await fetch("/compare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pergunta: trimmed }),
        signal: controller.signal,
      });

      if (!response.ok) {
        let detail = `Falha ao consultar API (/compare respondeu ${response.status}).`;
        try {
          const errBody = await response.json();
          if (typeof errBody?.detail === "string") {
            detail = errBody.detail;
          }
        } catch {
          // mantém mensagem padrão se resposta não for JSON
        }
        throw new Error(detail);
      }

      const payload: CompareResponse = await response.json();
      if (controller.signal.aborted) return;

      setResult(payload);
      setDisplayedQuestion(payload.pergunta_exibicao || trimmed);
      setRunId((id) => id + 1);
      setTimestamp(formatNow());

      if (!payload.encontrou) {
        setLiveAnnouncement(
          "Portão RAG acionado: pergunta fora de escopo bloqueada antes do modelo com zero tokens de geração."
        );
      } else {
        setLiveAnnouncement(
          `Comparação concluída via ${payload.provider}: modo enxuto usou ${payload.enxuto.mensagens.length} mensagem contra ${payload.verboso.mensagens.length} do verboso, economia de ${payload.economia.percentual.toFixed(0)} por cento.`
        );
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      const message = err instanceof Error ? err.message : "Erro inesperado ao comparar modos.";
      setError(message);
    } finally {
      if (abortRef.current === controller) {
        clearSkeletonTimer();
        setLoading(false);
        setShowSkeleton(false);
      }
    }
  }

  useEffect(() => {
    void runCompare(INITIAL_QUESTION);
    return () => {
      abortRef.current?.abort();
      clearSkeletonTimer();
    };
  }, []);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void runCompare(question);
  }

  function handleTextareaKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void runCompare(question);
    }
  }

  function handleChipSelect(chipQuestion: string) {
    setQuestion(chipQuestion);
    void runCompare(chipQuestion);
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#F5F5F5] text-[#141414]">
      {/* Anúncio acessível contra cegueira à mudança */}
      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {liveAnnouncement}
      </div>

      {/* 1. Cabeçalho compacto para leitura em notebook compartilhado */}
      <header className="bg-blip-night text-white border-b-4 border-blip-action">
        <div className="mx-auto max-w-6xl px-5 py-4 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
              <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">Enxuto</h1>
              <p className="text-xs sm:text-sm text-blip-light">
                Loja Aurora (fictícia) · Custo por mensagem no atendimento conversacional
              </p>
            </div>
            <ProviderBadge
              provider={result?.provider ?? "offline"}
              usdToBrl={result?.usd_to_brl}
              cambioFonte={result?.cambio_fonte}
            />
          </div>

          <p className="rounded-lg bg-white/10 px-3.5 py-1.5 text-xs text-white/95">
            <strong>Premissa:</strong> tarifa Meta Brasil vigente desde 01/10/2026 (service:{" "}
            <span className="font-semibold tabular-nums">US$ 0,0068/msg</span> · marketing:{" "}
            <span className="font-semibold tabular-nums">US$ 0,0625/msg</span>), cota de 1.000
            mensagens gratuitas/mês já excedida.
          </p>
        </div>
      </header>

      {/* Conteúdo principal */}
      <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-4 space-y-4">
        {/* 2. Entrada + 3 mini-trilhas de chips (Lei de Hick + Lei de Fitts) */}
        <section className="rounded-2xl border border-neutral-200 bg-white p-4 shadow-xs space-y-3">
          <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row sm:items-end gap-2.5">
            <label htmlFor="pergunta-input" className="sr-only">
              Pergunta do cliente
            </label>
            <textarea
              id="pergunta-input"
              rows={2}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={handleTextareaKeyDown}
              placeholder="Digite uma pergunta para a Loja Aurora... (Enter para enviar)"
              className="min-h-[56px] flex-1 resize-y rounded-xl border border-neutral-300 bg-[#F5F5F5] px-4 py-2.5 text-base leading-snug text-[#141414] placeholder:text-neutral-600 focus:border-blip-action focus:bg-white focus:outline-none focus:ring-2 focus:ring-blip-light"
            />
            <button
              type="submit"
              disabled={!question.trim()}
              className="min-h-[48px] shrink-0 rounded-xl bg-blip-action px-6 py-2.5 text-base font-bold text-white shadow-xs hover:bg-blip-dark cursor-pointer disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blip-action focus-visible:ring-offset-2"
            >
              {loading ? "Comparando..." : "Comparar modos"}
            </button>
          </form>

          <QuestionChips activeQuestion={question} onSelect={handleChipSelect} />

          {/* Ilusão de trabalho honesta: só aparece se o LLM demorar >180ms */}
          {showSkeleton && (
            <div
              role="status"
              className="flex items-center gap-2 rounded-lg bg-blip-light/35 px-3 py-1.5 text-xs font-medium text-blip-night"
            >
              <span className="h-2 w-2 rounded-full bg-blip-action animate-skeleton" aria-hidden="true" />
              Executando grafo LangGraph: mascarando PII → buscando na base (30 tópicos) / MCP → comparando Verboso vs Enxuto...
            </div>
          )}
        </section>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-red-300 bg-red-50 px-4 py-3 text-sm font-medium text-red-800"
          >
            {error}
          </div>
        )}

        {/* 3 & 4. Duas colunas lado a lado + cartões de métricas (esmaece resultado anterior durante loading) */}
        {(result || showSkeleton) && (
          <div className={loading && !showSkeleton ? "space-y-4 opacity-45 transition-opacity duration-150" : "space-y-4"}>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-stretch">
              <div className="flex flex-col gap-3">
                <ChatColumn
                  title="Modo Verboso"
                  subtitle="Contexto longo, confirmações e follow-up em múltiplas mensagens"
                  variant="verboso"
                  question={showSkeleton ? pendingQuestion : displayedQuestion}
                  messages={result?.verboso.mensagens ?? []}
                  timestamp={timestamp}
                  encontrou={result?.encontrou ?? true}
                  fontesUsadas={result?.fontes_usadas ?? []}
                  usouMcp={result?.usou_mcp ?? false}
                  piiMascarado={result?.pii_mascarado ?? false}
                  runId={runId}
                  showSkeleton={showSkeleton}
                />
                <MetricsCard
                  label="Verboso"
                  variant="verboso"
                  metrics={
                    result?.verboso ?? {
                      mensagens: [],
                      custo_usd: 0,
                      custo_brl: 0,
                      tokens_estimados: 0,
                    }
                  }
                  showSkeleton={showSkeleton}
                />
              </div>

              <div className="flex flex-col gap-3">
                <ChatColumn
                  title="Modo Enxuto"
                  subtitle="Resposta direta + fonte + próxima ação em 1 única mensagem"
                  variant="enxuto"
                  question={showSkeleton ? pendingQuestion : displayedQuestion}
                  messages={result?.enxuto.mensagens ?? []}
                  timestamp={timestamp}
                  encontrou={result?.encontrou ?? true}
                  fontesUsadas={result?.fontes_usadas ?? []}
                  usouMcp={result?.usou_mcp ?? false}
                  piiMascarado={result?.pii_mascarado ?? false}
                  runId={runId}
                  showSkeleton={showSkeleton}
                />
                <MetricsCard
                  label="Enxuto"
                  variant="enxuto"
                  metrics={
                    result?.enxuto ?? {
                      mensagens: [],
                      custo_usd: 0,
                      custo_brl: 0,
                      tokens_estimados: 0,
                    }
                  }
                  showSkeleton={showSkeleton}
                />
              </div>
            </div>

            {/* 5. Faixa de economia (Peak-End focal point) */}
            <SavingsBanner
              encontrou={result?.encontrou ?? true}
              economia={result?.economia ?? { percentual: 0, usd: 0, brl: 0 }}
              verbosoMsgs={result?.verboso.mensagens.length ?? 0}
              enxutoMsgs={result?.enxuto.mensagens.length ?? 0}
              runId={runId}
              showSkeleton={showSkeleton}
            />
          </div>
        )}
      </main>

      {/* Rodapé de transparência e não afiliação */}
      <footer className="border-t border-neutral-200 bg-white py-3 px-5 text-center text-xs font-medium text-neutral-800">
        Enxuto — Projeto independente de estudo sobre eficiência em agentes conversacionais, sem
        afiliação com a Blip ou com a Meta. Todos os dados da Loja Aurora são fictícios.
      </footer>
    </div>
  );
}

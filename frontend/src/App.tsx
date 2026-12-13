import {
  FormEvent,
  KeyboardEvent,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";

import { ChatColumn } from "./components/ChatColumn";
import { MetricsCard } from "./components/MetricsCard";
import { ProviderBadge } from "./components/ProviderBadge";
import { QuestionChips } from "./components/QuestionChips";
import { SavingsBanner } from "./components/SavingsBanner";
import type { CompareResponse, ModeResult, SavingsResult } from "./types";

const INITIAL_QUESTION =
  "Comprei um vestido e ficou grande, como faço a troca de tamanho?";

function getInitialQuestion(): string {
  if (typeof window === "undefined") return INITIAL_QUESTION;
  const fromQuery = new URLSearchParams(window.location.search).get("q")?.trim();
  return fromQuery || INITIAL_QUESTION;
}

/* Limiar anti-flash: offline responde em ~15ms (nunca pisca skeleton); Groq (~1-2s) exibe progresso honesto */
const SKELETON_DELAY_MS = 180;
/* Teto do auto-grow do textarea (~6 linhas confortáveis em text-base antes de habilitar rolagem interna) */
const MAX_TEXTAREA_HEIGHT_PX = 164;

/* Objetos constantes hoisted para preservar referências estáveis com React.memo */
const EMPTY_STRING_LIST: string[] = [];
const EMPTY_MODE_RESULT: ModeResult = {
  mensagens: EMPTY_STRING_LIST,
  custo_usd: 0,
  custo_brl: 0,
  tokens_estimados: 0,
};
const EMPTY_SAVINGS: SavingsResult = {
  percentual: 0,
  usd: 0,
  brl: 0,
};

const SPINNER_ICON = (
  <svg
    className="h-4 w-4 shrink-0 animate-subtle-spin"
    viewBox="0 0 20 20"
    fill="none"
    aria-hidden="true"
  >
    <circle cx="10" cy="10" r="7.5" stroke="currentColor" strokeWidth="2.2" strokeOpacity="0.3" />
    <path
      d="M10 2.5A7.5 7.5 0 0 1 17.5 10"
      stroke="currentColor"
      strokeWidth="2.2"
      strokeLinecap="round"
    />
  </svg>
);

function formatNow(): string {
  return new Date().toLocaleTimeString("pt-BR", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function App() {
  const initialQuestionRef = useRef<string>(getInitialQuestion());
  const [question, setQuestion] = useState(initialQuestionRef.current);
  const [pendingQuestion, setPendingQuestion] = useState(initialQuestionRef.current);
  const [displayedQuestion, setDisplayedQuestion] = useState(initialQuestionRef.current);
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [timestamp, setTimestamp] = useState<string>(() => formatNow());
  const [loading, setLoading] = useState(false);
  const [showSkeleton, setShowSkeleton] = useState(false);
  const [runId, setRunId] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [liveAnnouncement, setLiveAnnouncement] = useState("");

  const abortRef = useRef<AbortController | null>(null);
  const skeletonTimerRef = useRef<number | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useLayoutEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    const nextHeight = Math.min(el.scrollHeight, MAX_TEXTAREA_HEIGHT_PX);
    el.style.height = `${nextHeight}px`;
    el.style.overflowY = el.scrollHeight > MAX_TEXTAREA_HEIGHT_PX ? "auto" : "hidden";
  }, [question]);

  const clearSkeletonTimer = useCallback(() => {
    if (skeletonTimerRef.current !== null) {
      window.clearTimeout(skeletonTimerRef.current);
      skeletonTimerRef.current = null;
    }
  }, []);

  const runCompare = useCallback(
    async (queryText: string) => {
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
          let detail = `Falha ao consultar API (/compare respondeu ${response.status}). Tente novamente em instantes.`;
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
        const message =
          err instanceof Error
            ? err.message
            : "Erro inesperado ao comparar modos. Tente enviar a pergunta novamente.";
        setError(message);
      } finally {
        if (abortRef.current === controller) {
          clearSkeletonTimer();
          setLoading(false);
          setShowSkeleton(false);
        }
      }
    },
    [clearSkeletonTimer]
  );

  useEffect(() => {
    void runCompare(initialQuestionRef.current);
    return () => {
      abortRef.current?.abort();
      clearSkeletonTimer();
    };
  }, [runCompare, clearSkeletonTimer]);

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

  const handleChipSelect = useCallback(
    (chipQuestion: string) => {
      setQuestion(chipQuestion);
      void runCompare(chipQuestion);
    },
    [runCompare]
  );

  const hasComparisonView = result !== null || showSkeleton;
  const activeQuestionForColumns = showSkeleton ? pendingQuestion : displayedQuestion;
  const verbosoMetrics = result?.verboso ?? EMPTY_MODE_RESULT;
  const enxutoMetrics = result?.enxuto ?? EMPTY_MODE_RESULT;
  const fontesUsadas = result?.fontes_usadas ?? EMPTY_STRING_LIST;
  const economia = result?.economia ?? EMPTY_SAVINGS;
  const describedBy = error ? "pergunta-hint pergunta-error" : "pergunta-hint";

  return (
    <div className="min-h-dvh flex flex-col bg-surface-canvas text-ink-primary">
      {/* Skip link WCAG 2.2 AA para navegação por teclado */}
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-blip-action focus:px-4 focus:py-2 focus:text-sm focus:font-bold focus:text-white focus:shadow-md focus:outline-none focus:ring-2 focus:ring-white"
      >
        Pular para o conteúdo principal
      </a>

      {/* Anúncio acessível contra cegueira à mudança */}
      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {liveAnnouncement}
      </div>

      {/* 1. Cabeçalho compacto para leitura em notebook compartilhado */}
      <header className="bg-blip-night text-white border-b-4 border-blip-action">
        <div className="mx-auto max-w-6xl px-5 py-4 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
              <h1
                translate="no"
                className="text-2xl sm:text-3xl font-extrabold tracking-tight text-balance"
              >
                Enxuto
              </h1>
              <p className="text-xs sm:text-sm text-blip-light">
                <span translate="no">Loja Aurora</span> (fictícia) · Custo por mensagem no
                atendimento conversacional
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
            <span className="font-semibold tabular-nums">US$&nbsp;0,0068/msg</span> · marketing:{" "}
            <span className="font-semibold tabular-nums">US$&nbsp;0,0625/msg</span>), cota de 1.000
            mensagens gratuitas/mês já excedida.
          </p>
        </div>
      </header>

      {/* Conteúdo principal */}
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto w-full max-w-6xl flex-1 px-5 py-4 space-y-4 focus:outline-none"
      >
        {/* 2. Entrada + 3 mini-trilhas de chips (Lei de Hick + Lei de Fitts) */}
        <section
          aria-label="Pergunta e trilhas de demonstração"
          className="rounded-2xl border border-neutral-200 bg-white p-4 space-y-3"
        >
          <form onSubmit={handleSubmit} className="space-y-1.5">
            <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
              <label
                htmlFor="pergunta-input"
                className="text-xs font-bold uppercase tracking-wider text-neutral-800"
              >
                Pergunta do cliente
              </label>
              <span id="pergunta-hint" className="text-xs font-medium text-neutral-700">
                Enter envia · Shift+Enter quebra linha
              </span>
            </div>

            <div className="flex flex-col sm:flex-row sm:items-end gap-2.5">
              <textarea
                ref={textareaRef}
                id="pergunta-input"
                name="pergunta"
                rows={1}
                autoComplete="off"
                aria-describedby={describedBy}
                aria-invalid={error !== null}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={handleTextareaKeyDown}
                placeholder="Ex.: Comprei um vestido e ficou grande, como faço a troca?…"
                className="min-h-[48px] flex-1 resize-none rounded-xl border border-neutral-300 bg-surface-canvas px-4 py-2.5 text-base leading-snug text-ink-primary placeholder:text-neutral-600 focus-visible:border-blip-action focus-visible:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blip-light"
              />
              <button
                type="submit"
                disabled={!question.trim()}
                aria-busy={loading}
                className="inline-flex min-h-[48px] shrink-0 items-center justify-center gap-2 rounded-xl bg-blip-action px-6 py-2.5 text-base font-bold text-white hover:bg-blip-dark cursor-pointer disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blip-action focus-visible:ring-offset-2"
              >
                {loading ? SPINNER_ICON : null}
                <span>{loading ? "Comparando..." : "Comparar modos"}</span>
              </button>
            </div>
          </form>

          <QuestionChips activeQuestion={question} onSelect={handleChipSelect} />

          {/* Ilusão de trabalho honesta: só aparece se o LLM demorar >180ms */}
          {showSkeleton ? (
            <div
              role="status"
              className="flex items-center gap-2 rounded-lg bg-blip-light/35 px-3 py-1.5 text-xs font-medium text-blip-night"
            >
              <span
                className="h-2 w-2 rounded-full bg-blip-action animate-skeleton"
                aria-hidden="true"
              />
              <span>
                Executando grafo <span translate="no">LangGraph</span>: mascarando PII → buscando na
                base (30 tópicos) / <span translate="no">MCP</span> → comparando Verboso vs Enxuto...
              </span>
            </div>
          ) : null}
        </section>

        {error !== null ? (
          <div
            id="pergunta-error"
            role="alert"
            className="rounded-xl border border-red-300 bg-red-50 px-4 py-3 text-sm font-medium text-red-800"
          >
            {error}
          </div>
        ) : null}

        {/* 3 & 4. Duas colunas lado a lado + cartões de métricas (esmaece resultado anterior durante loading) */}
        {hasComparisonView ? (
          <div
            className={
              loading && !showSkeleton
                ? "space-y-4 opacity-45 transition-opacity duration-150"
                : "space-y-4"
            }
          >
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-stretch">
              <div className="flex flex-col gap-3">
                <ChatColumn
                  title="Modo Verboso"
                  subtitle="Contexto longo, confirmações e follow-up em múltiplas mensagens"
                  variant="verboso"
                  question={activeQuestionForColumns}
                  messages={verbosoMetrics.mensagens}
                  timestamp={timestamp}
                  encontrou={result?.encontrou ?? true}
                  fontesUsadas={fontesUsadas}
                  usouMcp={result?.usou_mcp ?? false}
                  piiMascarado={result?.pii_mascarado ?? false}
                  runId={runId}
                  showSkeleton={showSkeleton}
                />
                <MetricsCard
                  label="Verboso"
                  variant="verboso"
                  metrics={verbosoMetrics}
                  showSkeleton={showSkeleton}
                />
              </div>

              <div className="flex flex-col gap-3">
                <ChatColumn
                  title="Modo Enxuto"
                  subtitle="Resposta direta + fonte + próxima ação em 1 única mensagem"
                  variant="enxuto"
                  question={activeQuestionForColumns}
                  messages={enxutoMetrics.mensagens}
                  timestamp={timestamp}
                  encontrou={result?.encontrou ?? true}
                  fontesUsadas={fontesUsadas}
                  usouMcp={result?.usou_mcp ?? false}
                  piiMascarado={result?.pii_mascarado ?? false}
                  runId={runId}
                  showSkeleton={showSkeleton}
                />
                <MetricsCard
                  label="Enxuto"
                  variant="enxuto"
                  metrics={enxutoMetrics}
                  showSkeleton={showSkeleton}
                />
              </div>
            </div>

            {/* 5. Faixa de economia (Peak-End focal point) */}
            <SavingsBanner
              encontrou={result?.encontrou ?? true}
              economia={economia}
              verbosoMsgs={verbosoMetrics.mensagens.length}
              enxutoMsgs={enxutoMetrics.mensagens.length}
              runId={runId}
              showSkeleton={showSkeleton}
            />
          </div>
        ) : null}
      </main>

      {/* Rodapé de transparência e não afiliação */}
      <footer className="border-t border-neutral-200 bg-white py-3 px-5 text-center text-xs font-medium text-neutral-800">
        <span translate="no">Enxuto</span> — Projeto independente de estudo sobre eficiência em
        agentes conversacionais, sem afiliação com a <span translate="no">Blip</span> ou com a{" "}
        <span translate="no">Meta</span>. Todos os dados da{" "}
        <span translate="no">Loja Aurora</span> são fictícios.
      </footer>
    </div>
  );
}

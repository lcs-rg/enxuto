import { FormEvent, useEffect, useState } from "react";

import { ChatColumn } from "./components/ChatColumn";
import { MetricsCard } from "./components/MetricsCard";
import { ProviderBadge } from "./components/ProviderBadge";
import { QuestionChips } from "./components/QuestionChips";
import { SavingsBanner } from "./components/SavingsBanner";
import type { CompareResponse } from "./types";

const INITIAL_QUESTION =
  "Comprei um vestido e ficou grande, como faço a troca de tamanho?";

function formatNow(): string {
  return new Date().toLocaleTimeString("pt-BR", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function App() {
  const [question, setQuestion] = useState(INITIAL_QUESTION);
  const [submittedQuestion, setSubmittedQuestion] = useState(INITIAL_QUESTION);
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [timestamp, setTimestamp] = useState<string>(formatNow());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function runCompare(queryText: string) {
    const trimmed = queryText.trim();
    if (!trimmed) return;

    setLoading(true);
    setError(null);
    setSubmittedQuestion(trimmed);

    try {
      const response = await fetch("/compare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pergunta: trimmed }),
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
      setResult(payload);
      setTimestamp(formatNow());
    } catch (err) {
      const message = err instanceof Error ? err.message : "Erro inesperado ao comparar modos.";
      setError(message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void runCompare(INITIAL_QUESTION);
  }, []);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void runCompare(question);
  }

  function handleChipSelect(chipQuestion: string) {
    setQuestion(chipQuestion);
    void runCompare(chipQuestion);
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#F5F5F5] text-[#141414]">
      {/* Cabeçalho com nome, provider ativo e premissas Meta visíveis */}
      <header className="bg-blip-night text-white border-b-4 border-blip-action">
        <div className="mx-auto max-w-6xl px-6 py-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="text-3xl font-extrabold tracking-tight">Enxuto</h1>
              <p className="mt-1 text-sm text-blip-light">
                Loja Aurora (fictícia) · Comparação de custo por mensagem no atendimento conversacional
              </p>
            </div>
            <ProviderBadge
              provider={result?.provider ?? "offline"}
              usdToBrl={result?.usd_to_brl}
              cambioFonte={result?.cambio_fonte}
            />
          </div>

          <p className="mt-3 rounded-xl bg-white/10 px-4 py-2 text-xs sm:text-sm text-white/95">
            <strong>Premissa da demo:</strong> tarifa Meta Brasil vigente desde 01/10/2026 (service:{" "}
            <span className="font-semibold tabular-nums">US$ 0,0068/msg</span> · marketing:{" "}
            <span className="font-semibold tabular-nums">US$ 0,0625/msg</span>), assumindo a cota de
            1.000 mensagens gratuitas/mês já excedida.
          </p>
        </div>
      </header>

      {/* Conteúdo principal */}
      <main className="mx-auto w-full max-w-6xl flex-1 px-6 py-6 space-y-5">
        {/* Entrada + chips clicáveis */}
        <section className="rounded-2xl border border-neutral-200 bg-white p-5 shadow-xs space-y-4">
          <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-3">
            <label htmlFor="pergunta-input" className="sr-only">
              Pergunta do cliente
            </label>
            <input
              id="pergunta-input"
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Digite uma pergunta para a Loja Aurora..."
              className="flex-1 rounded-xl border border-neutral-300 bg-[#F5F5F5] px-4 py-3 text-base text-[#141414] focus:border-blip-action focus:bg-white focus:outline-none focus:ring-2 focus:ring-blip-light"
            />
            <button
              type="submit"
              disabled={loading || !question.trim()}
              className="rounded-xl bg-blip-action px-6 py-3 text-base font-bold text-white shadow-xs hover:bg-blip-dark transition-colors cursor-pointer disabled:opacity-50"
            >
              {loading ? "Comparando..." : "Comparar modos"}
            </button>
          </form>

          <QuestionChips
            activeQuestion={question}
            disabled={loading}
            onSelect={handleChipSelect}
          />
        </section>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-red-300 bg-red-50 px-4 py-3 text-sm font-medium text-red-800"
          >
            {error}
          </div>
        )}

        {/* Duas colunas lado a lado + cartões de métricas + faixa de economia */}
        {result && (
          <>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 items-stretch">
              <div className="flex flex-col gap-4">
                <ChatColumn
                  title="Modo Verboso"
                  subtitle="Contexto longo, confirmações e follow-up em múltiplas mensagens"
                  variant="verboso"
                  question={submittedQuestion}
                  messages={result.verboso.mensagens}
                  timestamp={timestamp}
                  encontrou={result.encontrou}
                  fontesUsadas={result.fontes_usadas}
                  usouMcp={result.usou_mcp}
                  piiMascarado={result.pii_mascarado}
                />
                <MetricsCard label="Verboso" variant="verboso" metrics={result.verboso} />
              </div>

              <div className="flex flex-col gap-4">
                <ChatColumn
                  title="Modo Enxuto"
                  subtitle="Resposta direta + fonte + próxima ação em 1 única mensagem"
                  variant="enxuto"
                  question={submittedQuestion}
                  messages={result.enxuto.mensagens}
                  timestamp={timestamp}
                  encontrou={result.encontrou}
                  fontesUsadas={result.fontes_usadas}
                  usouMcp={result.usou_mcp}
                  piiMascarado={result.pii_mascarado}
                />
                <MetricsCard label="Enxuto" variant="enxuto" metrics={result.enxuto} />
              </div>
            </div>

            <SavingsBanner
              encontrou={result.encontrou}
              economia={result.economia}
              verbosoMsgs={result.verboso.mensagens.length}
              enxutoMsgs={result.enxuto.mensagens.length}
            />
          </>
        )}
      </main>

      {/* Rodapé de transparência e não afiliação */}
      <footer className="border-t border-neutral-200 bg-white py-4 px-6 text-center text-xs text-neutral-500">
        Enxuto — Projeto independente de estudo sobre eficiência em agentes conversacionais, sem
        afiliação com a Blip ou com a Meta. Todos os dados da Loja Aurora são fictícios.
      </footer>
    </div>
  );
}

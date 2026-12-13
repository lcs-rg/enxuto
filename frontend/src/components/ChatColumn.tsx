import { MessageBubble } from "./MessageBubble";

interface ChatColumnProps {
  title: string;
  subtitle: string;
  variant: "verboso" | "enxuto";
  question: string;
  messages: string[];
  timestamp: string;
  encontrou: boolean;
  fontesUsadas: string[];
  usouMcp: boolean;
  piiMascarado: boolean;
  runId: number;
  showSkeleton: boolean;
}

export function ChatColumn({
  title,
  subtitle,
  variant,
  question,
  messages,
  timestamp,
  encontrou,
  fontesUsadas,
  usouMcp,
  piiMascarado,
  runId,
  showSkeleton,
}: ChatColumnProps) {
  const isEnxuto = variant === "enxuto";
  const skeletonCount = isEnxuto ? 1 : 4;

  return (
    <section
      className={[
        "flex flex-col rounded-2xl overflow-hidden border bg-white",
        /* Von Restorff: moldura discreta no Verboso para a coluna Enxuto liderar o foco visual */
        isEnxuto
          ? "border-blip-action/70 ring-1 ring-blip-light shadow-sm"
          : "border-neutral-200 shadow-xs",
      ].join(" ")}
    >
      {/* Cabeçalho da coluna */}
      <header
        className={[
          "flex items-center justify-between gap-2 px-5 py-3",
          isEnxuto ? "bg-blip-dark text-white" : "bg-neutral-800 text-white",
        ].join(" ")}
      >
        <div>
          <h2 className="text-base sm:text-lg font-bold tracking-tight">{title}</h2>
          <p className="text-xs text-white/95">{subtitle}</p>
        </div>
        <span
          className={[
            "whitespace-nowrap shrink-0 rounded-full px-3 py-1 text-xs sm:text-sm font-bold tabular-nums",
            showSkeleton
              ? "bg-white/15 text-white/90"
              : isEnxuto
                ? "bg-blip-action text-white ring-1 ring-blip-light/60"
                : messages.length > 1
                  ? "bg-red-600/90 text-white"
                  : "bg-white/15 text-white",
          ].join(" ")}
        >
          {showSkeleton
            ? "..."
            : `${messages.length} ${messages.length === 1 ? "mensagem" : "mensagens"}`}
        </span>
      </header>

      {/* Selos de estado (Portão RAG / MCP / PII) */}
      {!showSkeleton && (!encontrou || usouMcp || piiMascarado) && (
        <div className="flex flex-wrap gap-2 border-b border-neutral-200 bg-neutral-50 px-5 py-2 text-xs font-semibold">
          {!encontrou && (
            <span className="rounded-full bg-blip-night px-3 py-0.5 text-white">
              Portão RAG acionado · 0 tokens de geração
            </span>
          )}
          {usouMcp && (
            <span className="rounded-full bg-blip-action px-3 py-0.5 text-white">
              Consultou via MCP
            </span>
          )}
          {piiMascarado && (
            <span className="rounded-full bg-neutral-800 px-3 py-0.5 text-white">
              PII mascarado antes do retrieval e do LLM
            </span>
          )}
        </div>
      )}

      {/* Área de conversa estilo chat genérico */}
      <div
        className={[
          "flex-1 space-y-2.5 p-4 sm:p-5 min-h-[245px]",
          isEnxuto ? "bg-blip-light/20" : "bg-[#F5F5F5]",
        ].join(" ")}
      >
        {/* Balão da pergunta do cliente */}
        <div className="flex justify-end">
          <div className="max-w-[85%] rounded-2xl rounded-tr-sm bg-blip-night px-4 py-2 text-sm text-white">
            <p>{question}</p>
            <div className="mt-1 text-right text-xs text-white/95 tabular-nums">
              Cliente · {timestamp}
            </div>
          </div>
        </div>

        {/* Skeleton fiel ao layout durante espera real (>180ms) ou balões escalonados */}
        {showSkeleton ? (
          <div className="space-y-2.5 max-w-[92%]" aria-busy="true" aria-label={`Carregando ${title}`}>
            {Array.from({ length: skeletonCount }).map((_, idx) => (
              <div
                key={`sk-${variant}-${idx}`}
                className={[
                  "animate-skeleton rounded-2xl rounded-tl-sm border px-4 py-3 space-y-2",
                  isEnxuto
                    ? "bg-white/90 border-blip-light"
                    : "bg-white/80 border-neutral-200",
                ].join(" ")}
              >
                <div className="h-3.5 w-11/12 rounded bg-neutral-200" />
                <div className="h-3.5 w-8/12 rounded bg-neutral-200" />
              </div>
            ))}
          </div>
        ) : (
          <div className="space-y-2 max-w-[94%]">
            {messages.map((msg, idx) => (
              <MessageBubble
                key={`${runId}-${variant}-${idx}`}
                text={msg}
                timestamp={timestamp}
                accent={isEnxuto ? "enxuto" : "neutral"}
                index={idx}
                total={messages.length}
              />
            ))}
          </div>
        )}
      </div>

      {/* Rodapé de grounding: apenas fontes usadas */}
      <footer className="border-t border-neutral-200 bg-white px-5 py-2.5 text-xs text-neutral-800">
        <span className="font-semibold text-[#141414]">Fontes usadas: </span>
        {showSkeleton ? (
          <span className="inline-block h-3.5 w-36 align-middle rounded bg-neutral-200 animate-skeleton ml-1" />
        ) : fontesUsadas.length > 0 ? (
          <span className="inline-flex flex-wrap gap-1.5 align-middle ml-1">
            {fontesUsadas.map((source) => (
              <code
                key={source}
                className="rounded bg-blip-light/65 px-2 py-0.5 font-mono text-[12px] font-medium text-blip-night"
              >
                {source}
              </code>
            ))}
          </span>
        ) : (
          <span className="font-medium text-neutral-800">Nenhuma (bloqueado pelo Portão RAG)</span>
        )}
      </footer>
    </section>
  );
}

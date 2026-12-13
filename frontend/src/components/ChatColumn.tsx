import { memo } from "react";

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

/* Ícones SVG estáticos hoisted (zero recriação por render; traço único 1.75px) */
const SHIELD_ICON = (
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
    <path d="M10 2.5 16.5 5v4.8c0 3.7-2.6 6.8-6.5 7.7-3.9-.9-6.5-4-6.5-7.7V5L10 2.5Z" />
  </svg>
);

const MCP_ICON = (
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
    <path d="M7.5 3.5v4m5-4v4M5 7.5h10v2a5 5 0 0 1-10 0v-2Zm5 7v2.5" />
  </svg>
);

const LOCK_ICON = (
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
    <rect x="4.5" y="9" width="11" height="7.5" rx="2" />
    <path d="M7 9V6.5a3 3 0 0 1 6 0V9" />
  </svg>
);

export const ChatColumn = memo(function ChatColumn({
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
  const headingId = `col-heading-${variant}`;
  const showBadges = !showSkeleton && (!encontrou || usouMcp || piiMascarado);

  return (
    <section
      aria-labelledby={headingId}
      className={[
        "flex-1 flex flex-col rounded-2xl overflow-hidden border bg-white",
        /* Von Restorff: moldura discreta no Verboso para a coluna Enxuto liderar o foco visual */
        isEnxuto ? "border-blip-action/75 shadow-sm" : "border-neutral-200",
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
          <h2 id={headingId} className="text-base sm:text-lg font-bold tracking-tight text-balance">
            {title}
          </h2>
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
            : `${messages.length}\u00A0${messages.length === 1 ? "mensagem" : "mensagens"}`}
        </span>
      </header>

      {/* Selos de estado (Portão RAG / MCP / PII) com ícone + texto (nunca só cor) */}
      {showBadges ? (
        <div className="flex flex-wrap gap-2 border-b border-neutral-200 bg-neutral-50 px-5 py-2 text-xs font-semibold">
          {!encontrou ? (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-blip-night px-3 py-0.5 text-white">
              {SHIELD_ICON}
              Portão RAG acionado · 0 tokens de geração
            </span>
          ) : null}
          {usouMcp ? (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-blip-action px-3 py-0.5 text-white">
              {MCP_ICON}
              Consultou via <span translate="no">MCP</span>
            </span>
          ) : null}
          {piiMascarado ? (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-neutral-800 px-3 py-0.5 text-white">
              {LOCK_ICON}
              PII mascarado antes do retrieval e do LLM
            </span>
          ) : null}
        </div>
      ) : null}

      {/* Área de conversa estilo chat genérico */}
      <div
        className={[
          "flex-1 space-y-2.5 p-4 sm:p-5 min-h-[245px]",
          isEnxuto ? "bg-blip-light/20" : "bg-surface-canvas",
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
          <div
            className="space-y-2.5 max-w-[92%]"
            aria-busy="true"
            aria-label={`Carregando ${title}`}
          >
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
        <span className="font-semibold text-ink-primary">Fontes usadas: </span>
        {showSkeleton ? (
          <span className="inline-block h-3.5 w-36 align-middle rounded bg-neutral-200 animate-skeleton ml-1" />
        ) : fontesUsadas.length > 0 ? (
          <span className="inline-flex flex-wrap gap-1.5 align-middle ml-1">
            {fontesUsadas.map((source) => (
              <code
                key={source}
                translate="no"
                className="rounded bg-blip-light/65 px-2 py-0.5 font-mono text-[12px] font-medium text-blip-night"
              >
                {source}
              </code>
            ))}
          </span>
        ) : (
          <span className="font-medium text-neutral-800">
            Nenhuma (bloqueado pelo Portão RAG)
          </span>
        )}
      </footer>
    </section>
  );
});

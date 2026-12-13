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
}: ChatColumnProps) {
  const isEnxuto = variant === "enxuto";

  return (
    <section
      className={[
        "flex flex-col rounded-2xl overflow-hidden border bg-white shadow-xs",
        isEnxuto ? "border-blip-action/60 ring-1 ring-blip-light" : "border-neutral-300",
      ].join(" ")}
    >
      {/* Cabeçalho da coluna */}
      <header
        className={[
          "flex items-center justify-between gap-2 px-5 py-3.5",
          isEnxuto ? "bg-blip-dark text-white" : "bg-neutral-800 text-white",
        ].join(" ")}
      >
        <div>
          <h2 className="text-lg font-bold tracking-tight">{title}</h2>
          <p className="text-xs text-white/80">{subtitle}</p>
        </div>
        <span
          className={[
            "rounded-full px-3 py-1 text-sm font-bold tabular-nums",
            isEnxuto
              ? "bg-blip-action text-white ring-1 ring-blip-light/60"
              : "bg-red-600/90 text-white",
          ].join(" ")}
        >
          {messages.length} {messages.length === 1 ? "mensagem" : "mensagens"}
        </span>
      </header>

      {/* Selos de estado (Portão RAG / MCP / PII) */}
      {(!encontrou || usouMcp || piiMascarado) && (
        <div className="flex flex-wrap gap-2 border-b border-neutral-200 bg-neutral-50 px-5 py-2.5 text-xs font-semibold">
          {!encontrou && (
            <span className="rounded-full bg-blip-night px-3 py-1 text-white">
              Portão RAG acionado · 0 tokens de geração
            </span>
          )}
          {usouMcp && (
            <span className="rounded-full bg-blip-action px-3 py-1 text-white">
              Consultou via MCP
            </span>
          )}
          {piiMascarado && (
            <span className="rounded-full bg-neutral-800 px-3 py-1 text-white">
              PII mascarado antes do LLM
            </span>
          )}
        </div>
      )}

      {/* Área de conversa estilo chat genérico */}
      <div
        className={[
          "flex-1 space-y-3 p-5 min-h-[270px]",
          isEnxuto ? "bg-blip-light/25" : "bg-[#F5F5F5]",
        ].join(" ")}
      >
        {/* Balão da pergunta do cliente */}
        <div className="flex justify-end">
          <div className="max-w-[85%] rounded-2xl rounded-tr-sm bg-blip-night px-4 py-2.5 text-sm text-white shadow-xs">
            <p>{question}</p>
            <div className="mt-1 text-right text-[11px] text-blip-light/90 tabular-nums">
              Cliente · {timestamp}
            </div>
          </div>
        </div>

        {/* Balões de resposta do agente */}
        <div className="space-y-2.5 max-w-[92%]">
          {messages.map((msg, idx) => (
            <MessageBubble
              key={`${variant}-${idx}`}
              text={msg}
              timestamp={timestamp}
              accent={isEnxuto ? "enxuto" : "neutral"}
              index={idx}
              total={messages.length}
            />
          ))}
        </div>
      </div>

      {/* Rodapé de grounding: apenas fontes usadas */}
      <footer className="border-t border-neutral-200 bg-white px-5 py-3 text-xs text-neutral-600">
        <span className="font-semibold text-neutral-800">Fontes usadas: </span>
        {fontesUsadas.length > 0 ? (
          <span className="inline-flex flex-wrap gap-1.5 align-middle ml-1">
            {fontesUsadas.map((source) => (
              <code
                key={source}
                className="rounded bg-blip-light/60 px-2 py-0.5 font-mono text-[12px] text-blip-night"
              >
                {source}
              </code>
            ))}
          </span>
        ) : (
          <span className="text-neutral-500">Nenhuma (bloqueado pelo Portão RAG)</span>
        )}
      </footer>
    </section>
  );
}

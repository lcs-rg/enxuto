interface QuestionChip {
  label: string;
  question: string;
  kind?: "kb" | "mcp" | "offtopic";
}

const EXAMPLE_QUESTIONS: QuestionChip[] = [
  {
    label: "Troca de tamanho",
    question: "Comprei um vestido e ficou grande, como faço a troca de tamanho?",
    kind: "kb",
  },
  {
    label: "Rastreio",
    question: "Como faço para rastrear meu pedido da Loja Aurora?",
    kind: "kb",
  },
  {
    label: "Pix e desconto",
    question: "Vocês dão desconto pagando no Pix? Quanto tempo vale o QR Code?",
    kind: "kb",
  },
  {
    label: "Cupom",
    question: "Existe algum cupom de desconto para primeira compra?",
    kind: "kb",
  },
  {
    label: "Carrinho",
    question: "Os itens que deixei no carrinho ficam reservados?",
    kind: "kb",
  },
  {
    label: "Pedido AUR-1042 (MCP)",
    question: "Qual o status e rastreio do pedido AUR-1042?",
    kind: "mcp",
  },
  {
    label: "Estoque Vestido M (MCP)",
    question: "Tem estoque do Vestido Midi Linho tamanho M?",
    kind: "mcp",
  },
  {
    label: "Fora de escopo (Portão RAG)",
    question: "Qual a previsão do tempo em São Paulo amanhã?",
    kind: "offtopic",
  },
];

interface QuestionChipsProps {
  activeQuestion: string;
  disabled: boolean;
  onSelect: (question: string) => void;
}

export function QuestionChips({ activeQuestion, disabled, onSelect }: QuestionChipsProps) {
  return (
    <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Perguntas de exemplo">
      <span className="text-xs font-semibold uppercase tracking-wide text-neutral-500 mr-1">
        Exemplos rápidos:
      </span>
      {EXAMPLE_QUESTIONS.map((chip) => {
        const isSelected = activeQuestion.trim() === chip.question;
        const isOffTopic = chip.kind === "offtopic";
        const isMcp = chip.kind === "mcp";
        return (
          <button
            key={chip.label}
            type="button"
            disabled={disabled}
            onClick={() => onSelect(chip.question)}
            className={[
              "rounded-full px-3.5 py-1.5 text-sm font-medium transition-colors cursor-pointer disabled:opacity-50",
              isSelected
                ? "bg-blip-action text-white shadow-xs"
                : isOffTopic
                  ? "bg-neutral-200 text-neutral-800 hover:bg-neutral-300"
                  : isMcp
                    ? "bg-blip-night/10 text-blip-dark ring-1 ring-blip-action/40 hover:bg-blip-light/70"
                    : "bg-blip-light/55 text-blip-night hover:bg-blip-light",
            ].join(" ")}
          >
            {chip.label}
          </button>
        );
      })}
    </div>
  );
}

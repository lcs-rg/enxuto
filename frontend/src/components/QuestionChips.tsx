import { memo } from "react";

interface QuestionChip {
  label: string;
  question: string;
}

interface ChipGroup {
  title: string;
  tone: "kb" | "mcp" | "guardrail";
  chips: QuestionChip[];
}

/* Lei de Hick: 3 mini-trilhas claras separando o que cada clique demonstra na entrevista */
const CHIP_GROUPS: ChipGroup[] = [
  {
    title: "Base (30 tópicos)",
    tone: "kb",
    chips: [
      {
        label: "Troca de tamanho",
        question: "Comprei um vestido e ficou grande, como faço a troca de tamanho?",
      },
      {
        label: "Pix e desconto",
        question: "Vocês dão desconto pagando no Pix? Quanto tempo vale o QR Code?",
      },
      {
        label: "Cashback Aurora Club",
        question: "Como funciona o cashback do Aurora Club?",
      },
    ],
  },
  {
    title: "MCP (Ação)",
    tone: "mcp",
    chips: [
      {
        label: "Pedido AUR-1042",
        question: "Qual o status e rastreio do pedido AUR-1042?",
      },
      {
        label: "Estoque Vestido M",
        question: "Tem estoque do Vestido Midi Linho tamanho M?",
      },
    ],
  },
  {
    title: "Guardrails",
    tone: "guardrail",
    chips: [
      {
        label: "Fora de escopo",
        question: "Qual a previsão do tempo em São Paulo amanhã?",
      },
      {
        label: "Teste PII (CPF)",
        question:
          "Como faço a troca de tamanho? Meu CPF é 123.456.789-00 e e-mail ana@teste.com",
      },
    ],
  },
];

interface QuestionChipsProps {
  activeQuestion: string;
  onSelect: (question: string) => void;
}

export const QuestionChips = memo(function QuestionChips({
  activeQuestion,
  onSelect,
}: QuestionChipsProps) {
  const normalizedActive = activeQuestion.trim();

  return (
    <div
      className="flex flex-wrap items-center gap-x-5 gap-y-2.5"
      role="group"
      aria-label="Trilhas de demonstração"
    >
      {CHIP_GROUPS.map((group) => (
        <div key={group.title} className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-bold uppercase tracking-wider text-neutral-800 mr-0.5">
            {group.title}
          </span>
          {group.chips.map((chip) => {
            const isSelected = normalizedActive === chip.question;
            const toneClass =
              group.tone === "guardrail"
                ? "bg-white text-blip-night ring-1 ring-neutral-400 hover:ring-blip-action hover:bg-blip-light/25"
                : group.tone === "mcp"
                  ? "bg-blip-night/8 text-blip-dark ring-1 ring-blip-action/40 hover:bg-blip-light/60"
                  : "bg-blip-light/50 text-blip-night ring-1 ring-blip-light hover:bg-blip-light/90";

            return (
              /* Ação frequente: sem animação de clique/hover; foco por teclado nítido; alvo confortável */
              <button
                key={chip.label}
                type="button"
                aria-pressed={isSelected}
                onClick={() => onSelect(chip.question)}
                className={[
                  "min-h-[38px] sm:min-h-[36px] rounded-full px-3.5 py-1.5 text-xs sm:text-sm font-medium cursor-pointer",
                  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blip-action focus-visible:ring-offset-2",
                  isSelected ? "bg-blip-action text-white ring-2 ring-blip-dark" : toneClass,
                ].join(" ")}
              >
                {chip.label}
              </button>
            );
          })}
        </div>
      ))}
    </div>
  );
});

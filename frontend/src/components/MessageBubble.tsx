import { memo } from "react";

interface MessageBubbleProps {
  text: string;
  timestamp: string;
  accent: "neutral" | "enxuto";
  index: number;
  total: number;
}

export const MessageBubble = memo(function MessageBubble({
  text,
  timestamp,
  accent,
  index,
  total,
}: MessageBubbleProps) {
  const isEnxuto = accent === "enxuto";
  /* Staggered entrance curto (45ms por balão, total <200ms) reforçando contraste 4 vs 1 */
  const delayMs = Math.min(index * 45, 180);

  return (
    <div
      style={{ animationDelay: `${delayMs}ms` }}
      className={[
        "animate-bubble-enter rounded-2xl rounded-tl-sm px-4 py-2.5 text-[15px] leading-relaxed border",
        isEnxuto
          ? "bg-white border-blip-action/45 text-ink-primary"
          : "bg-white border-neutral-200/90 text-ink-primary",
      ].join(" ")}
    >
      <p className="whitespace-pre-line">{text}</p>
      <div className="mt-1.5 flex items-center justify-between gap-3 text-xs font-medium text-neutral-800 tabular-nums">
        <span>
          Msg&nbsp;{index + 1} de {total}
        </span>
        <span>{timestamp}</span>
      </div>
    </div>
  );
});

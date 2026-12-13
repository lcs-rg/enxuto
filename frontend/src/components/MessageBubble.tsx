interface MessageBubbleProps {
  text: string;
  timestamp: string;
  accent: "neutral" | "enxuto";
  index: number;
  total: number;
}

export function MessageBubble({ text, timestamp, accent, index, total }: MessageBubbleProps) {
  const isEnxuto = accent === "enxuto";
  return (
    <div
      className={[
        "rounded-2xl rounded-tl-sm px-4 py-3 text-[15px] leading-relaxed shadow-xs border",
        isEnxuto
          ? "bg-white border-blip-action/40 text-[#141414] ring-1 ring-blip-light"
          : "bg-white border-neutral-200 text-[#141414]",
      ].join(" ")}
    >
      <p className="whitespace-pre-line">{text}</p>
      <div className="mt-2 flex items-center justify-between gap-3 text-xs text-neutral-500 tabular-nums">
        <span>
          Msg {index + 1} de {total}
        </span>
        <span>{timestamp}</span>
      </div>
    </div>
  );
}

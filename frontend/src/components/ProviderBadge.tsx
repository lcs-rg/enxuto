import { memo } from "react";

interface ProviderBadgeProps {
  provider: string;
  usdToBrl?: number;
  cambioFonte?: "ao_vivo" | "cache" | "configurado";
}

const CAMBIO_LABEL: Record<string, string> = {
  ao_vivo: "câmbio ao vivo",
  cache: "câmbio em cache",
  configurado: "câmbio configurado",
};

export const ProviderBadge = memo(function ProviderBadge({
  provider,
  usdToBrl,
  cambioFonte,
}: ProviderBadgeProps) {
  const isFallback = provider.toLowerCase().includes("fallback");
  const isLive = provider !== "offline" && !isFallback;

  return (
    <div className="flex flex-wrap items-center gap-2 text-xs font-medium">
      <span
        className={[
          "inline-flex items-center gap-1.5 rounded-full px-3 py-1 ring-1",
          isFallback
            ? "bg-amber-500/20 text-amber-100 ring-amber-300/50"
            : "bg-white/12 text-white ring-white/20",
        ].join(" ")}
      >
        <span
          className={[
            "h-2 w-2 rounded-full",
            isFallback ? "bg-amber-300" : isLive ? "bg-blip-shamrock" : "bg-blip-brand",
          ].join(" ")}
          aria-hidden="true"
        />
        <span>Provider:</span>
        <strong translate="no" className="uppercase tracking-wide">
          {provider}
        </strong>
      </span>
      {usdToBrl !== undefined && Boolean(cambioFonte) ? (
        <span className="inline-flex items-center rounded-full bg-white/10 px-3 py-1 text-blip-light ring-1 ring-white/15 tabular-nums">
          US$&nbsp;1 = R$&nbsp;{usdToBrl.toFixed(2).replace(".", ",")} (
          {CAMBIO_LABEL[cambioFonte!]})
        </span>
      ) : null}
    </div>
  );
});

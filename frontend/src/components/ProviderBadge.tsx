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

export function ProviderBadge({ provider, usdToBrl, cambioFonte }: ProviderBadgeProps) {
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs font-medium">
      <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-white ring-1 ring-white/25">
        <span className="h-2 w-2 rounded-full bg-blip-brand" aria-hidden="true" />
        Provider: <strong className="uppercase tracking-wide">{provider}</strong>
      </span>
      {usdToBrl !== undefined && cambioFonte && (
        <span className="inline-flex items-center rounded-full bg-white/10 px-3 py-1 text-blip-light ring-1 ring-white/15 tabular-nums">
          US$ 1 = R$ {usdToBrl.toFixed(2).replace(".", ",")} ({CAMBIO_LABEL[cambioFonte]})
        </span>
      )}
    </div>
  );
}

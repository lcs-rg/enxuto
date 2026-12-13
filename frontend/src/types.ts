/** Contrato JSON estrito devolvido por POST /compare (zero regra de negócio no front). */

export interface ModeResult {
  mensagens: string[];
  custo_usd: number;
  custo_brl: number;
  tokens_estimados: number;
}

export interface SavingsResult {
  percentual: number;
  usd: number;
  brl: number;
}

export interface CompareResponse {
  encontrou: boolean;
  fontes_usadas: string[];
  provider: string;
  usd_to_brl: number;
  cambio_fonte: "ao_vivo" | "cache" | "configurado";
  usou_mcp: boolean;
  pii_mascarado: boolean;
  pergunta_exibicao: string;
  verboso: ModeResult;
  enxuto: ModeResult;
  economia: SavingsResult;
}

"""Servidor MCP local via stdio ('loja-tools') com dados 100% fictícios da Loja Aurora."""

import unicodedata

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("loja-tools")

# Pedidos 100% fictícios da Loja Aurora em status variados para demonstração de ação via MCP
_FAKE_ORDERS: dict[str, dict[str, str]] = {
    "AUR-1042": {
        "codigo_pedido": "AUR-1042",
        "item": "Vestido Midi Linho (M)",
        "status": "Em transporte",
        "transportadora": "Aurora Express (fictícia)",
        "rastreio": "BR987654321AUR",
        "previsao": "2 dias úteis",
    },
    "AUR-2088": {
        "codigo_pedido": "AUR-2088",
        "item": "Camisa Social Branca (M)",
        "status": "Em separação no centro de distribuição",
        "transportadora": "Correios SEDEX",
        "rastreio": "Aguardando postagem",
        "previsao": "4 dias úteis",
    },
    "AUR-3015": {
        "codigo_pedido": "AUR-3015",
        "item": "Calça Alfaiataria Bege (P)",
        "status": "Entregue",
        "transportadora": "Aurora Express (fictícia)",
        "rastreio": "BR123456789AUR",
        "previsao": "Entregue em 10/12/2026",
    },
    "AUR-4110": {
        "codigo_pedido": "AUR-4110",
        "item": "Blazer Estruturado Azul-Marinho (G)",
        "status": "Aguardando pagamento Pix",
        "transportadora": "A definir após aprovação",
        "rastreio": "Pendente de faturamento",
        "previsao": "3 dias úteis após aprovação",
    },
    "AUR-5290": {
        "codigo_pedido": "AUR-5290",
        "item": "Tênis Casual Branco Minimalista (38)",
        "status": "Disponível para retirada em Ponto Parceiro (SP)",
        "transportadora": "Ponto Parceiro Aurora Paulista",
        "rastreio": "RET-5290-SP",
        "previsao": "Retirada disponível até 19/12/2026",
    },
    "AUR-6401": {
        "codigo_pedido": "AUR-6401",
        "item": "Bolsa Tote Estruturada Preta (Único)",
        "status": "Em verificação com a transportadora (atraso registrado)",
        "transportadora": "Aurora Express (fictícia)",
        "rastreio": "BR555444333AUR",
        "previsao": "Retorno garantido em até 24h úteis",
    },
}

# Estoque 100% fictício alinhado aos 6 arquivos de catálogo em kb/
_FAKE_INVENTORY: list[dict[str, object]] = [
    {"produto": "Vestido Midi Linho", "tamanho": "P", "quantidade": 3},
    {"produto": "Vestido Midi Linho", "tamanho": "M", "quantidade": 4},
    {"produto": "Vestido Midi Linho", "tamanho": "G", "quantidade": 0},
    {"produto": "Vestido Tubinho Alfaiataria", "tamanho": "M", "quantidade": 5},
    {"produto": "Camisa Social Branca", "tamanho": "P", "quantidade": 6},
    {"produto": "Camisa Social Branca", "tamanho": "M", "quantidade": 7},
    {"produto": "Camisa Social Branca", "tamanho": "G", "quantidade": 2},
    {"produto": "Blusa Canelada Manga Curta", "tamanho": "M", "quantidade": 9},
    {"produto": "Calça Alfaiataria Bege", "tamanho": "P", "quantidade": 2},
    {"produto": "Calça Alfaiataria Bege", "tamanho": "M", "quantidade": 5},
    {"produto": "Blazer Estruturado Azul-Marinho", "tamanho": "M", "quantidade": 3},
    {"produto": "Blazer Estruturado Azul-Marinho", "tamanho": "G", "quantidade": 1},
    {"produto": "Mocassim Couro Sintético Caramelo", "tamanho": "37", "quantidade": 4},
    {"produto": "Tênis Casual Branco Minimalista", "tamanho": "38", "quantidade": 6},
]


def _normalize(text: str) -> str:
    nfd = unicodedata.normalize("NFD", text.lower().strip())
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


@mcp.tool()
def consultar_pedido(codigo_pedido: str) -> dict[str, object]:
    """Consulta status e código de rastreio de um pedido fictício da Loja Aurora (ex.: AUR-1042)."""
    code = codigo_pedido.strip().upper()
    order = _FAKE_ORDERS.get(code)
    if not order:
        return {
            "encontrado": False,
            "codigo_pedido": code,
            "mensagem": f"Pedido {code} não localizado no sistema fictício da Loja Aurora.",
        }
    return {"encontrado": True, **order}


@mcp.tool()
def verificar_estoque(produto: str, tamanho: str) -> dict[str, object]:
    """Verifica disponibilidade em estoque fictício da Loja Aurora por produto e tamanho."""
    target_product = _normalize(produto)
    target_size = tamanho.strip().upper()

    for item in _FAKE_INVENTORY:
        item_name = str(item["produto"])
        item_size = str(item["tamanho"]).upper()
        norm_name = _normalize(item_name)
        if item_size == target_size and (target_product in norm_name or norm_name in target_product):
            qty = int(item["quantidade"])
            return {
                "encontrado": True,
                "produto": item_name,
                "tamanho": item_size,
                "disponivel": qty > 0,
                "quantidade": qty,
            }

    return {
        "encontrado": False,
        "produto": produto.strip(),
        "tamanho": target_size,
        "disponivel": False,
        "quantidade": 0,
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")

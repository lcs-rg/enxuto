"""Servidor MCP local via stdio ('loja-tools') com dados 100% fictícios da Loja Aurora."""

import unicodedata

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("loja-tools")

# Pedidos 100% fictícios da Loja Aurora para demonstração de ação via MCP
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
}

# Estoque 100% fictício (chave normalizada: produto sem acento + tamanho)
_FAKE_INVENTORY: list[dict[str, object]] = [
    {"produto": "Vestido Midi Linho", "tamanho": "P", "quantidade": 3},
    {"produto": "Vestido Midi Linho", "tamanho": "M", "quantidade": 4},
    {"produto": "Vestido Midi Linho", "tamanho": "G", "quantidade": 0},
    {"produto": "Camisa Social Branca", "tamanho": "M", "quantidade": 7},
    {"produto": "Camisa Social Branca", "tamanho": "G", "quantidade": 2},
    {"produto": "Calça Alfaiataria Bege", "tamanho": "P", "quantidade": 2},
    {"produto": "Calça Alfaiataria Bege", "tamanho": "M", "quantidade": 5},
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

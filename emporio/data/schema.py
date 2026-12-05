"""Column aliases so official Artefact CSVs can replace synthetic files with minimal mapping."""

from __future__ import annotations

PRODUCT_ALIASES: dict[str, list[str]] = {
    "sku": ["sku", "codigo", "codigo_produto", "product_id"],
    "name": ["name", "nome", "product_name", "descricao"],
    "category": ["category", "categoria", "tipo"],
    "brand": ["brand", "marca"],
    "price_brl": ["price_brl", "preco", "preço", "price", "valor"],
    "stock_qty": ["stock_qty", "estoque", "quantidade_estoque", "stock"],
    "description": ["description", "descricao_longa", "detalhes"],
}

CUSTOMER_ALIASES: dict[str, list[str]] = {
    "customer_id": ["customer_id", "id_cliente", "cliente_id"],
    "name": ["name", "nome"],
    "email": ["email", "e_mail"],
    "cpf": ["cpf", "documento"],
    "phone": ["phone", "telefone", "celular"],
}

ORDER_ALIASES: dict[str, list[str]] = {
    "order_id": ["order_id", "pedido", "id_pedido"],
    "customer_id": ["customer_id", "id_cliente"],
    "order_date": ["order_date", "data", "data_pedido"],
    "status": ["status", "situacao", "situação"],
    "sku": ["sku", "codigo_produto"],
    "quantity": ["quantity", "quantidade", "qty"],
    "line_total_brl": ["line_total_brl", "total", "valor_total", "total_linha"],
}

PROMOTION_ALIASES: dict[str, list[str]] = {
    "promo_id": ["promo_id", "id", "codigo"],
    "title": ["title", "titulo", "título", "nome"],
    "start_date": ["start_date", "inicio", "data_inicio"],
    "end_date": ["end_date", "fim", "data_fim"],
    "discount_percent": ["discount_percent", "desconto", "percentual"],
    "categories": ["categories", "categorias", "categoria"],
}
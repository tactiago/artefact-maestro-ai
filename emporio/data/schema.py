"""Column aliases so official Artefact CSVs map into the internal tool model."""

from __future__ import annotations

PRODUCT_ALIASES: dict[str, list[str]] = {
    "sku": ["sku", "product_id", "codigo", "codigo_produto"],
    "name": ["name", "nome", "product_name", "descricao"],
    "category": ["category", "categoria", "tipo"],
    "category_id": ["category_id", "id_categoria"],
    "brand": ["brand", "marca"],
    "price_brl": ["price_brl", "preco", "preço", "price", "valor"],
    "stock_qty": ["stock_qty", "stock_quantity", "estoque", "quantidade_estoque", "stock"],
    "status": ["status", "situacao", "situação"],
    "description": ["description", "descricao_longa", "detalhes"],
}

CATEGORY_ALIASES: dict[str, list[str]] = {
    "category_id": ["category_id", "id"],
    "name": ["name", "nome"],
    "description": ["description", "descricao"],
}

CUSTOMER_ALIASES: dict[str, list[str]] = {
    "customer_id": ["customer_id", "id_cliente", "cliente_id"],
    "name": ["name", "nome"],
    "email": ["email", "e_mail"],
    "cpf": ["cpf", "documento"],
    "phone": ["phone", "telefone", "celular"],
    "city": ["city", "cidade"],
}

ORDER_ALIASES: dict[str, list[str]] = {
    "order_id": ["order_id", "pedido", "id_pedido"],
    "customer_id": ["customer_id", "id_cliente"],
    "order_date": ["order_date", "data", "data_pedido"],
    "status": ["status", "situacao", "situação"],
    "total_brl": ["total_brl", "total", "valor_total"],
    "payment_method": ["payment_method", "pagamento", "forma_pagamento"],
    "tracking_code": ["tracking_code", "codigo_rastreio", "rastreio"],
    "estimated_delivery": ["estimated_delivery", "previsao_entrega", "entrega_prevista"],
    "notes": ["notes", "observacoes", "observações"],
    "sku": ["sku", "codigo_produto", "product_id"],
    "quantity": ["quantity", "quantidade", "qty"],
    "line_total_brl": ["line_total_brl", "total", "valor_total", "total_linha"],
}

ORDER_ITEM_ALIASES: dict[str, list[str]] = {
    "order_id": ["order_id", "pedido", "id_pedido"],
    "product_id": ["product_id", "sku", "codigo_produto"],
    "quantity": ["quantity", "quantidade", "qty"],
}

PROMOTION_ALIASES: dict[str, list[str]] = {
    "promo_id": ["promo_id", "promotion_id", "id", "codigo"],
    "product_id": ["product_id", "sku"],
    "title": ["title", "titulo", "título", "nome", "description", "descricao"],
    "discount_percent": ["discount_percent", "desconto", "percentual"],
    "is_active": ["is_active", "ativo", "active"],
    "start_date": ["start_date", "inicio", "data_inicio"],
    "end_date": ["end_date", "fim", "data_fim"],
    "categories": ["categories", "categorias", "categoria"],
}
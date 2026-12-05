"""One-off generator for synthetic store data (run locally to regenerate)."""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def write_products() -> None:
    rows = [
        # sku, name, category, brand, price_brl, stock_qty, description
        ("VIOL-001", "Violão Giannini N-10 Clássico", "violão", "Giannini", 549.90, 8, "Nylon, ideal para iniciantes."),
        ("VIOL-002", "Violão Michael VM19F Folk", "violão", "Michael", 699.00, 5, "Aço, tampo em spruce."),
        ("VIOL-003", "Violão Takamine GD20-NS", "violão", "Takamine", 1899.00, 3, "Dreadnought com tampo em spruce."),
        ("VIOL-004", "Violão Strinberg SD200", "violão", "Strinberg", 459.00, 0, "Esgotado — previsão de reposição em 15 dias."),
        ("VIOL-005", "Violão Tagima Memphis MD18", "violão", "Tagima", 799.90, 12, "Corpo em mogno."),
        ("VIOL-006", "Violão Yamaha C40", "violão", "Yamaha", 949.00, 6, "Clássico para estudo."),
        ("VIOL-007", "Violão Giannini GW11-CE", "violão", "Giannini", 620.00, 4, "Cutaway com captação."),
        ("VIOL-008", "Violão Rozini RX 201", "violão", "Rozini", 850.00, 2, "Violão de fingering."),
        ("GUIT-001", "Guitarra Tagima TG-530", "guitarra", "Tagima", 1299.00, 7, "Strato HH."),
        ("GUIT-002", "Guitarra Giannini G100 HSS", "guitarra", "Giannini", 990.00, 4, "Iniciante."),
        ("GUIT-003", "Guitarra Fender Player Stratocaster", "guitarra", "Fender", 8990.00, 1, "Importada."),
        ("BAIX-001", "Baixo Tagima Millenium 4", "baixo", "Tagima", 1599.00, 5, "4 cordas."),
        ("BAIX-002", "Baixo Michael BMM5", "baixo", "Michael", 1890.00, 2, "5 cordas ativo."),
        ("TECL-001", "Teclado Casio CT-S200", "teclado", "Casio", 1199.00, 9, "61 teclas."),
        ("TECL-002", "Teclado Yamaha PSR-E373", "teclado", "Yamaha", 2499.00, 3, "Com acompanhamentos."),
        ("TECL-003", "Teclado Roland GO:Keys", "teclado", "Roland", 3290.00, 2, "Bluetooth."),
        ("DRUM-001", "Bateria Pearl Roadshow", "bateria", "Pearl", 4490.00, 2, "Kit completo com pratos."),
        ("DRUM-002", "Caixa Ludwig Breakbeats", "bateria", "Ludwig", 3890.00, 1, "Kit compacto."),
        ("ACC-CAB-01", "Cabo P10 3m", "acessório", "Hayonik", 39.90, 50, "Instrumento."),
        ("ACC-PAL-01", "Palheta Dunlop 0.73 (12un)", "acessório", "Dunlop", 24.90, 100, ""),
        ("ACC-COR-01", "Correia Couro Preta", "acessório", "Giannini", 89.90, 30, ""),
    ]
    # pad to ~50 items with variations
    extra_violoes = [
        ("VIOL-009", "Violão Harmonics GVA-110", "violão", "Harmonics", 399.00, 15, ""),
        ("VIOL-010", "Violão PHX VS-20", "violão", "PHX", 329.90, 20, ""),
        ("VIOL-011", "Violão Crafter D-7/NC", "violão", "Crafter", 990.00, 0, ""),
        ("VIOL-012", "Violão Eagle DMR-215", "violão", "Eagle", 759.00, 6, ""),
    ]
    extra_guitars = [
        ("GUIT-004", "Guitarra Strinberg STS100", "guitarra", "Strinberg", 749.00, 8, ""),
        ("GUIT-005", "Guitarra Squier Affinity Tele", "guitarra", "Squier", 2199.00, 3, ""),
        ("GUIT-006", "Guitarra Ibanez GRX40", "guitarra", "Ibanez", 1699.00, 5, ""),
    ]
    extra = extra_violoes + extra_guitars
    for i, cat in enumerate(["baixo", "teclado", "bateria", "acessório"]):
        for j in range(3):
            sku = f"X{i}{j}-GEN"
            rows.append(
                (
                    sku,
                    f"Item genérico {cat} {j+1}",
                    cat,
                    "Genérico",
                    199.0 + i * 100 + j * 50,
                    j % 3,
                    "",
                )
            )
    rows.extend(extra)
    with (DATA / "products.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["sku", "name", "category", "brand", "price_brl", "stock_qty", "description"])
        w.writerows(rows)


def write_customers() -> None:
    rows = [
        ("CUST-1001", "Ana Paula Silva", "ana.paula@email.com", "12345678901", "11987654321"),
        ("CUST-1002", "Bruno Costa", "bruno.costa@email.com", "98765432100", "67999887766"),
        ("CUST-1003", "Carla Mendes", "carla.m@email.com", "11122233344", "67991234567"),
        ("CUST-1004", "Diego Alves", "diego.alves@email.com", "55566677788", "67990001122"),
        ("CUST-1005", "Fernanda Rocha", "fernanda.r@email.com", "99988877766", "67998877665"),
    ]
    with (DATA / "customers.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["customer_id", "name", "email", "cpf", "phone"])
        w.writerows(rows)


def write_orders() -> None:
    rows = [
        ("ORD-5001", "CUST-1001", "2025-11-20", "entregue", "VIOL-003", 1, 1899.00),
        ("ORD-5002", "CUST-1002", "2025-11-28", "em_transporte", "GUIT-001", 1, 1299.00),
        ("ORD-5003", "CUST-1003", "2025-12-01", "processando", "TECL-001", 1, 1199.00),
        ("ORD-5004", "CUST-1001", "2025-10-05", "cancelado", "ACC-CAB-01", 2, 79.80),
        ("ORD-5005", "CUST-1004", "2025-11-15", "aguardando_retirada", "VIOL-005", 1, 799.90),
    ]
    with (DATA / "orders.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "order_id",
                "customer_id",
                "order_date",
                "status",
                "sku",
                "quantity",
                "line_total_brl",
            ]
        )
        w.writerows(rows)


def write_promotions() -> None:
    rows = [
        ("PROMO-BF", "Black Friday Instrumentos", "2025-11-20", "2025-11-30", 15, "violão,guitarra"),
        ("PROMO-NAT", "Natal Teclados", "2025-12-01", "2025-12-24", 10, "teclado"),
        ("PROMO-ACC", "Acessórios 20%", "2025-12-01", "2025-12-31", 20, "acessório"),
    ]
    with (DATA / "promotions.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            ["promo_id", "title", "start_date", "end_date", "discount_percent", "categories"]
        )
        w.writerows(rows)


if __name__ == "__main__":
    DATA.mkdir(parents=True, exist_ok=True)
    write_products()
    write_customers()
    write_orders()
    write_promotions()
    print("Synthetic CSVs written to", DATA)
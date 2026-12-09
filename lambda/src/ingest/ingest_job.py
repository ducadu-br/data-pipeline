from datetime import datetime

from src.config import STORE_TOKENS, build_headers


def main(
    start_date: datetime,
    end_date: datetime,
    incremental: bool = True,
    stores: list[str] | None = None,
    *,
    include_cashiers: bool = False,
) -> None:
    # Importações locais para evitar circular import e manter o módulo leve no cold start
    # from src.ingest.inventory import main as ingest_inventory
    from src.ingest.sales import main as ingest_sales
    from src.ingest.sales_items import main as ingest_sales_items
    from src.ingest.sales_status_histories import main as ingest_sales_status_histories

    store_filter = {s.lower() for s in stores} if stores else None

    for store, token in STORE_TOKENS.items():
        if store_filter and store not in store_filter:
            print(f"[SKIP] Loja '{store}' não está no filtro {store_filter}")
            continue
        if not token:
            print(f"[WARN] Token não definido para loja '{store}' — pulando")
            continue

        print(f"\n===== INGEST STORE: {store.upper()} =====")
        headers = build_headers(token)

        # ingest_inventory(
        #     start_date=start_date,
        #     end_date=end_date,
        #     headers=headers,
        #     store=store,
        #     incremental=incremental,
        # )

        ingest_sales(
            start_date=start_date,
            end_date=end_date,
            headers=headers,
            store=store,
            incremental=incremental,
        )

        ingest_sales_items(
            start_date=start_date,
            end_date=end_date,
            headers=headers,
            store=store,
            incremental=incremental,
        )

        ingest_sales_status_histories(
            start_date=start_date,
            end_date=end_date,
            headers=headers,
            store=store,
            incremental=incremental,
        )

    if include_cashiers:
        from src.ingest.cashiers import main as ingest_cashiers

        ingest_cashiers(
            opened_from=start_date.date(),
            opened_to=end_date.date(),
            stores=stores,
        )
import clickhouse_connect
from clickhouse_connect.driver import Client

from src.config import Settings


def create_client(settings: Settings) -> Client:
    return clickhouse_connect.get_client(
        host=settings.CLICKHOUSE_HOST,
        port=settings.CLICKHOUSE_PORT,
        username=settings.CLICKHOUSE_USER,
        password=settings.CLICKHOUSE_PASSWORD,
        database=settings.CLICKHOUSE_DB,
        connect_timeout=3,
        send_receive_timeout=5,
        query_retries=0,
        settings={
            "async_insert": 0,
            "insert_deduplicate": 1,
            "deduplicate_blocks_in_dependent_materialized_views": 1,
        },
    )


def enable_insert_deduplication(client: Client) -> None:
    for table in ("dim_users", "fact_order_items", "agg_sales_by_minute"):
        client.command(
            f"ALTER TABLE {table} MODIFY SETTING non_replicated_deduplication_window = 128"
        )

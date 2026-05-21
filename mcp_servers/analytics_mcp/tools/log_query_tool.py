"""Direct asyncpg log queries."""
from __future__ import annotations

import os
import asyncpg

PG_USER = os.environ.get("POSTGRES_USER", "analytics")
PG_PASS = os.environ.get("POSTGRES_PASSWORD", "analytics123")
PG_DB = os.environ.get("POSTGRES_DB", "analytics")
PG_HOST = os.environ.get("POSTGRES_HOST", "postgres")


async def query_logs(intent: str | None = None, days: int = 7, limit: int = 200) -> list[dict]:
    conn = await asyncpg.connect(
        user=PG_USER, password=PG_PASS, database=PG_DB, host=PG_HOST,
    )
    try:
        if intent:
            rows = await conn.fetch(
                """
                SELECT id::text, session_id, timestamp, intent, resolved,
                       response_time_ms, user_message, bot_response
                FROM chatbot_events
                WHERE intent = $1 AND timestamp >= NOW() - ($2 || ' days')::interval
                ORDER BY timestamp DESC LIMIT $3
                """,
                intent, str(days), limit,
            )
        else:
            rows = await conn.fetch(
                """
                SELECT id::text, session_id, timestamp, intent, resolved,
                       response_time_ms, user_message, bot_response
                FROM chatbot_events
                WHERE timestamp >= NOW() - ($1 || ' days')::interval
                ORDER BY timestamp DESC LIMIT $2
                """,
                str(days), limit,
            )
        return [dict(r) for r in rows]
    finally:
        await conn.close()

"""Aiokafka consumer fanning chatbot-logs into WebSocket + Redis."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Optional

import redis.asyncio as aioredis
from aiokafka import AIOKafkaConsumer

from core.config import settings
from streaming.ws_manager import ws_manager

log = logging.getLogger("kafka.consumer")

_task: Optional[asyncio.Task] = None
_redis: Optional[aioredis.Redis] = None


async def _run() -> None:
    global _redis
    _redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    consumer = AIOKafkaConsumer(
        settings.KAFKA_TOPIC,
        bootstrap_servers=settings.KAFKA_BROKER,
        group_id="analytics-consumer",
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        auto_offset_reset="latest",
    )
    try:
        await consumer.start()
    except Exception as exc:
        log.warning("Kafka consumer failed to start: %s", exc)
        return

    try:
        async for msg in consumer:
            event = msg.value
            try:
                await _redis.setex("metrics:live", 60, json.dumps(event))
            except Exception as exc:
                log.debug("redis setex failed: %s", exc)
            await ws_manager.broadcast_json({"type": "event", "data": event})
    except asyncio.CancelledError:
        pass
    finally:
        await consumer.stop()


async def start_consumer() -> None:
    global _task
    _task = asyncio.create_task(_run())


async def stop_consumer() -> None:
    global _task, _redis
    if _task is not None:
        _task.cancel()
        try:
            await _task
        except Exception:
            pass
        _task = None
    if _redis is not None:
        await _redis.close()
        _redis = None

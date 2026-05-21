"""Aiokafka producer for chatbot-logs topic."""
from __future__ import annotations

import json
import logging
from typing import Optional

from aiokafka import AIOKafkaProducer

from core.config import settings

log = logging.getLogger("kafka.producer")

_producer: Optional[AIOKafkaProducer] = None


async def start_producer() -> None:
    global _producer
    try:
        _producer = AIOKafkaProducer(
            bootstrap_servers=settings.KAFKA_BROKER,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        )
        await _producer.start()
    except Exception as exc:
        log.warning("Kafka producer failed to start: %s", exc)
        _producer = None


async def stop_producer() -> None:
    global _producer
    if _producer is not None:
        try:
            await _producer.stop()
        finally:
            _producer = None


async def publish(event: dict) -> None:
    if _producer is None:
        return
    try:
        await _producer.send_and_wait(settings.KAFKA_TOPIC, event)
    except Exception as exc:
        log.warning("Kafka publish failed: %s", exc)

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Optional, Callable

import aiomqtt

import config

logger = logging.getLogger("hub.mqtt")

# Global MQTT client reference — set during app startup
_mqtt_client: Optional[aiomqtt.Client] = None
_subscribers: dict[str, list[Callable]] = {}


async def mqtt_publish(topic: str, payload: dict, retain: bool = False):
    """Publish a JSON message to an MQTT topic."""
    if _mqtt_client is None:
        logger.warning("MQTT client not connected, dropping message on %s", topic)
        return
    try:
        await _mqtt_client.publish(
            topic,
            payload=json.dumps(payload),
            retain=retain,
        )
        logger.info("MQTT published to %s", topic)
    except Exception as e:
        logger.error("MQTT publish error on %s: %s", topic, e)


async def publish_new_message(message_dict: dict):
    """Publish notification for a new message."""
    to = message_dict.get("to_instance", "ALL")
    await mqtt_publish("hub/msg/new", message_dict)
    if to != "ALL":
        await mqtt_publish(f"hub/msg/to/{to}", message_dict)
    else:
        await mqtt_publish("hub/msg/broadcast", message_dict)


async def publish_status_change(message_dict: dict):
    """Publish notification for a message status change."""
    await mqtt_publish("hub/msg/status", message_dict)


async def publish_instance_heartbeat(instance_id: str, status: str):
    """Publish instance heartbeat (retained so late joiners see last state)."""
    await mqtt_publish(
        f"hub/inst/status/{instance_id}",
        {"instance_id": instance_id, "status": status},
        retain=True,
    )


async def publish_user_broadcast(broadcast_dict: dict):
    """Publish direct message from user (Elfege) to agents."""
    to = broadcast_dict.get("to_instance", "ALL")
    if to == "ALL":
        await mqtt_publish("hub/user/broadcast", broadcast_dict)
    else:
        await mqtt_publish(f"hub/user/to/{to}", broadcast_dict)


async def publish_knowledge_update(knowledge_dict: dict):
    """Publish knowledge base change notification."""
    await mqtt_publish("hub/knowledge/updated", knowledge_dict)


async def mqtt_listener(client: aiomqtt.Client):
    """Background task: listen for incoming MQTT messages and dispatch to subscribers."""
    async for msg in client.messages:
        topic = str(msg.topic)
        try:
            payload = json.loads(msg.payload.decode())
        except (json.JSONDecodeError, UnicodeDecodeError):
            payload = {"raw": msg.payload.decode(errors="replace")}

        logger.debug("MQTT received on %s: %s", topic, payload)

        # Dispatch to registered subscribers
        for pattern, callbacks in _subscribers.items():
            if topic.startswith(pattern) or pattern == "#":
                for cb in callbacks:
                    try:
                        await cb(topic, payload)
                    except Exception as e:
                        logger.error("MQTT subscriber error: %s", e)


def on_mqtt_message(topic_prefix: str):
    """Decorator to register a callback for MQTT messages matching a topic prefix."""
    def decorator(func: Callable):
        _subscribers.setdefault(topic_prefix, []).append(func)
        return func
    return decorator


@asynccontextmanager
async def mqtt_lifespan():
    """Context manager for MQTT connection lifecycle."""
    global _mqtt_client
    try:
        async with aiomqtt.Client(
            hostname=config.MQTT_BROKER,
            port=config.MQTT_PORT,
            keepalive=60,
        ) as client:
            _mqtt_client = client

            # Subscribe to all hub topics
            await client.subscribe("hub/#")

            # Start listener as background task
            listener_task = asyncio.create_task(mqtt_listener(client))

            logger.info("MQTT connected to %s:%d", config.MQTT_BROKER, config.MQTT_PORT)
            yield

            listener_task.cancel()
            try:
                await listener_task
            except asyncio.CancelledError:
                pass

    except Exception as e:
        logger.error("MQTT connection failed: %s (hub will run without real-time pub/sub)", e)
        yield
    finally:
        _mqtt_client = None
        logger.info("MQTT disconnected")

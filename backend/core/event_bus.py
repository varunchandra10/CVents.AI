"""
event_bus.py — CVents.AI
In-Memory Asynchronous Pub-Sub Event Bus for Real-Time Workflow Telemetry.
Allows orchestrator stages to publish typed workflow events that are
streamed to WebSocket subscribers and telemetry subscribers.
"""

import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, Set
from pydantic import BaseModel

from backend.core.logging import get_logger

logger = get_logger("cvents.core.event_bus")


class AsyncEventBus:
    """
    Thread-safe, async in-memory pub-sub event bus.
    Subscribers receive events over dedicated asyncio.Queue channels.
    """

    def __init__(self) -> None:
        # Maps run_id -> set of subscriber queues
        self._subscribers: Dict[str, Set[asyncio.Queue[Dict[str, Any]]]] = {}
        # Global subscribers listening to all runs
        self._global_subscribers: Set[asyncio.Queue[Dict[str, Any]]] = set()
        self._lock = asyncio.Lock()

    async def subscribe(self, run_id: str) -> asyncio.Queue[Dict[str, Any]]:
        """Subscribes to events for a specific workflow run_id."""
        queue: asyncio.Queue[Dict[str, Any]] = asyncio.Queue()
        async with self._lock:
            if run_id not in self._subscribers:
                self._subscribers[run_id] = set()
            self._subscribers[run_id].add(queue)
        logger.debug("event_bus_subscribed", run_id=run_id)
        return queue

    async def subscribe_all(self) -> asyncio.Queue[Dict[str, Any]]:
        """Subscribes to all events across all workflow runs."""
        queue: asyncio.Queue[Dict[str, Any]] = asyncio.Queue()
        async with self._lock:
            self._global_subscribers.add(queue)
        return queue

    async def unsubscribe(self, run_id: str, queue: asyncio.Queue[Dict[str, Any]]) -> None:
        """Unsubscribes and cleans up a subscriber queue."""
        async with self._lock:
            if run_id in self._subscribers and queue in self._subscribers[run_id]:
                self._subscribers[run_id].remove(queue)
                if not self._subscribers[run_id]:
                    del self._subscribers[run_id]
            if queue in self._global_subscribers:
                self._global_subscribers.remove(queue)
        logger.debug("event_bus_unsubscribed", run_id=run_id)

    async def publish(self, run_id: str, event: Any) -> int:
        """
        Publishes an event to all subscribers of `run_id` and global subscribers.
        Accepts Pydantic models or plain dicts.
        Returns the number of recipients that received the event.
        """
        if isinstance(event, BaseModel):
            payload = event.model_dump(mode="json")
        elif isinstance(event, dict):
            payload = event
        else:
            payload = {
                "event": str(event),
                "run_id": run_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        async with self._lock:
            run_targets = set(self._subscribers.get(run_id, set()))
            global_targets = set(self._global_subscribers)

        all_targets = run_targets | global_targets
        delivered_count = 0

        for queue in all_targets:
            try:
                queue.put_nowait(payload)
                delivered_count += 1
            except asyncio.QueueFull:
                logger.warning("event_bus_queue_full", run_id=run_id)

        return delivered_count

    async def get_subscriber_count(self, run_id: str) -> int:
        """Returns the current number of active subscribers for a run_id."""
        async with self._lock:
            return len(self._subscribers.get(run_id, set())) + len(self._global_subscribers)


_GLOBAL_EVENT_BUS: AsyncEventBus | None = None


def get_event_bus() -> AsyncEventBus:
    """Returns the singleton application event bus."""
    global _GLOBAL_EVENT_BUS
    if _GLOBAL_EVENT_BUS is None:
        _GLOBAL_EVENT_BUS = AsyncEventBus()
    return _GLOBAL_EVENT_BUS

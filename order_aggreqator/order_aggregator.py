"""Aggregate order events into deterministic order summaries.

Events are deduplicated by ``event_id`` and processed in
``(timestamp, event_id)`` order. Conflicting records with the same event ID
are rejected. Item quantities are clamped at zero when items are removed.

For ``n`` events, processing takes O(n log n) time in the worst case and
O(n + s) space, where ``s`` is the number of distinct order/SKU pairs.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import NamedTuple, Optional


_EVENT_TYPES = {
    "CREATED",
    "ITEM_ADDED",
    "ITEM_REMOVED",
    "PAID",
    "CANCELLED",
}


class _OrderEvent(NamedTuple):
    order_id: str
    event_id: str
    event_type: str
    timestamp: int
    sku: Optional[str]
    qty: Optional[int]


def _required_string(event: Mapping[str, object], key: str) -> str:
    value = event.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{key} must be a non-empty string")
    return value


def _normalize_event(event: Mapping[str, object]) -> _OrderEvent:
    order_id = _required_string(event, "order_id")
    event_id = _required_string(event, "event_id")
    event_type = _required_string(event, "type")
    if event_type not in _EVENT_TYPES:
        raise ValueError(f"unsupported event type: {event_type}")

    timestamp = event.get("timestamp")
    if isinstance(timestamp, bool) or not isinstance(timestamp, int):
        raise ValueError("timestamp must be an integer")

    sku: Optional[str] = None
    qty: Optional[int] = None
    if event_type in {"ITEM_ADDED", "ITEM_REMOVED"}:
        sku = _required_string(event, "sku")
        raw_qty = event.get("qty")
        if isinstance(raw_qty, bool) or not isinstance(raw_qty, int) or raw_qty <= 0:
            raise ValueError("qty must be a positive integer for item events")
        qty = raw_qty

    return _OrderEvent(order_id, event_id, event_type, timestamp, sku, qty)


def summarize_orders(
    events: Iterable[Mapping[str, object]],
) -> list[dict[str, object]]:
    """Return one chronologically aggregated summary per order.

    ``CREATED`` is the initial status. ``CANCELLED`` sets the status to
    cancelled, including when it follows payment; payment after cancellation
    is ignored. Item changes are ignored once the current status is paid or
    cancelled.

    Identical duplicate event IDs are ignored. Reusing an event ID for a
    different normalized event raises ``ValueError``.
    """
    unique_events: dict[str, _OrderEvent] = {}
    for raw_event in events:
        if not isinstance(raw_event, Mapping):
            raise TypeError("each event must be a mapping")
        event = _normalize_event(raw_event)
        previous = unique_events.get(event.event_id)
        if previous is not None and previous != event:
            raise ValueError(f"conflicting events share event_id {event.event_id!r}")
        unique_events[event.event_id] = event

    events_by_order: dict[str, list[_OrderEvent]] = defaultdict(list)
    for event in unique_events.values():
        events_by_order[event.order_id].append(event)

    summaries: list[dict[str, object]] = []
    for order_id in sorted(events_by_order):
        status = "CREATED"
        items: dict[str, int] = {}

        for event in sorted(
            events_by_order[order_id],
            key=lambda item: (item.timestamp, item.event_id),
        ):
            if event.event_type == "CREATED":
                if status not in {"PAID", "CANCELLED"}:
                    status = "CREATED"
            elif event.event_type == "ITEM_ADDED":
                if status not in {"PAID", "CANCELLED"}:
                    assert event.sku is not None and event.qty is not None
                    items[event.sku] = items.get(event.sku, 0) + event.qty
            elif event.event_type == "ITEM_REMOVED":
                if status not in {"PAID", "CANCELLED"}:
                    assert event.sku is not None and event.qty is not None
                    remaining = max(0, items.get(event.sku, 0) - event.qty)
                    if remaining:
                        items[event.sku] = remaining
                    else:
                        items.pop(event.sku, None)
            elif event.event_type == "PAID":
                if status != "CANCELLED":
                    status = "PAID"
            elif event.event_type == "CANCELLED":
                status = "CANCELLED"

        summaries.append(
            {
                "order_id": order_id,
                "status": status,
                "items": dict(sorted(items.items())),
            }
        )

    return summaries

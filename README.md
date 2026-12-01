# Order Event Aggregator

Aggregate order events into deterministic summaries. The aggregator handles
duplicate and out-of-order events, tracks item quantities, and enforces order
state transitions.

## Requirements

- Python 3.9 or later
- `pytest` to run the test suite

Install the test dependency in your active environment:

```bash
python -m pip install -r requirements.txt
```

## Run the example

From the project directory:

```bash
python main.py
```

The example prints:

```text
Order Summaries:
[{'order_id': 'A', 'status': 'PAID', 'items': {'P1': 2}}]
```

## Use the function

Import `summarize_orders` from the package and pass it an iterable of event
dictionaries:

```python
from order_aggreqator import summarize_orders

events = [
    {
        "order_id": "A",
        "event_id": "e1",
        "type": "CREATED",
        "timestamp": 1,
    },
    {
        "order_id": "A",
        "event_id": "e2",
        "type": "ITEM_ADDED",
        "sku": "P1",
        "qty": 2,
        "timestamp": 2,
    },
    {
        "order_id": "A",
        "event_id": "e3",
        "type": "PAID",
        "timestamp": 3,
    },
]

summaries = summarize_orders(events)
print(summaries)
```

The result is a list of summaries sorted by `order_id`:

```python
[{"order_id": "A", "status": "PAID", "items": {"P1": 2}}]
```

## Event format and behavior

Every event must include:

- `order_id`: non-empty string identifying the order
- `event_id`: non-empty string identifying the event
- `type`: `CREATED`, `ITEM_ADDED`, `ITEM_REMOVED`, `PAID`, or `CANCELLED`
- `timestamp`: integer timestamp

`ITEM_ADDED` and `ITEM_REMOVED` events also require a non-empty `sku` and a
positive integer `qty`.

Events are deduplicated globally by `event_id`. Repeated identical events are
ignored; conflicting records with the same ID raise `ValueError`. Events for
each order are applied by ascending `(timestamp, event_id)`, so equal
timestamps have a stable ordering. Item removals clamp the quantity at zero,
and SKUs with zero quantity are omitted from the result.

Each order starts with status `CREATED`. Item changes are ignored after the
order is paid or cancelled. A `PAID` event after cancellation is ignored;
`CANCELLED` sets the status to cancelled, including if it follows payment.
Item changes before a `CREATED` event are processed, and repeated `CREATED`
events do not reset existing items.

Invalid events raise `TypeError` or `ValueError` rather than being silently
discarded.

## Tests

Run the test suite with either command:

```bash
python -m unittest discover -s tests -v
```

or:

```bash
python -m pytest
```

## Complexity

For `n` input events, deduplication and grouping take expected `O(n)` time.
Sorting takes `O(n log n)` time in the worst case. The implementation uses
`O(n + s)` auxiliary space, where `s` is the number of distinct order/SKU
pairs retained in the summaries.
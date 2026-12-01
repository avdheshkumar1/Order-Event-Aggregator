import unittest

from order_aggreqator.order_aggregator import summarize_orders


class SummarizeOrdersTests(unittest.TestCase):
    def test_example_deduplicates_and_summarizes(self) -> None:
        events = [
            {
                "order_id": "A",
                "event_id": "e2",
                "type": "ITEM_ADDED",
                "sku": "P1",
                "qty": 2,
                "timestamp": 2,
            },
            {"order_id": "A", "event_id": "e1", "type": "CREATED", "timestamp": 1},
            {"order_id": "A", "event_id": "e3", "type": "PAID", "timestamp": 3},
            {
                "order_id": "A",
                "event_id": "e2",
                "type": "ITEM_ADDED",
                "sku": "P1",
                "qty": 2,
                "timestamp": 2,
            },
        ]

        self.assertEqual(
            summarize_orders(events),
            [{"order_id": "A", "status": "PAID", "items": {"P1": 2}}],
        )

    def test_events_are_ordered_by_timestamp_then_event_id(self) -> None:
        events = [
            {
                "order_id": "A",
                "event_id": "b",
                "type": "ITEM_REMOVED",
                "sku": "P1",
                "qty": 2,
                "timestamp": 2,
            },
            {
                "order_id": "A",
                "event_id": "a",
                "type": "ITEM_ADDED",
                "sku": "P1",
                "qty": 4,
                "timestamp": 2,
            },
        ]

        self.assertEqual(summarize_orders(events)[0]["items"], {"P1": 2})

    def test_removal_cannot_make_quantity_negative(self) -> None:
        events = [
            {
                "order_id": "A",
                "event_id": "a",
                "type": "ITEM_ADDED",
                "sku": "P1",
                "qty": 2,
                "timestamp": 1,
            },
            {
                "order_id": "A",
                "event_id": "b",
                "type": "ITEM_REMOVED",
                "sku": "P1",
                "qty": 3,
                "timestamp": 2,
            },
        ]

        self.assertEqual(summarize_orders(events)[0]["items"], {})

    def test_item_changes_after_payment_or_cancellation_are_ignored(self) -> None:
        events = [
            {"order_id": "A", "event_id": "1", "type": "CREATED", "timestamp": 1},
            {
                "order_id": "A",
                "event_id": "2",
                "type": "ITEM_ADDED",
                "sku": "P1",
                "qty": 1,
                "timestamp": 2,
            },
            {"order_id": "A", "event_id": "3", "type": "PAID", "timestamp": 3},
            {
                "order_id": "A",
                "event_id": "4",
                "type": "ITEM_ADDED",
                "sku": "P2",
                "qty": 1,
                "timestamp": 4,
            },
            {"order_id": "B", "event_id": "5", "type": "CANCELLED", "timestamp": 1},
            {"order_id": "B", "event_id": "6", "type": "PAID", "timestamp": 2},
            {
                "order_id": "B",
                "event_id": "7",
                "type": "ITEM_ADDED",
                "sku": "P3",
                "qty": 1,
                "timestamp": 3,
            },
        ]

        self.assertEqual(
            summarize_orders(events),
            [
                {"order_id": "A", "status": "PAID", "items": {"P1": 1}},
                {"order_id": "B", "status": "CANCELLED", "items": {}},
            ],
        )

    def test_orders_and_sku_keys_are_sorted(self) -> None:
        events = [
            {
                "order_id": "B",
                "event_id": "b",
                "type": "ITEM_ADDED",
                "sku": "Z",
                "qty": 1,
                "timestamp": 1,
            },
            {
                "order_id": "B",
                "event_id": "a",
                "type": "ITEM_ADDED",
                "sku": "A",
                "qty": 1,
                "timestamp": 1,
            },
            {"order_id": "A", "event_id": "c", "type": "CREATED", "timestamp": 1},
        ]

        self.assertEqual(
            summarize_orders(events),
            [
                {"order_id": "A", "status": "CREATED", "items": {}},
                {"order_id": "B", "status": "CREATED", "items": {"A": 1, "Z": 1}},
            ],
        )

    def test_conflicting_duplicate_event_ids_are_rejected(self) -> None:
        events = [
            {"order_id": "A", "event_id": "same", "type": "CREATED", "timestamp": 1},
            {"order_id": "B", "event_id": "same", "type": "CREATED", "timestamp": 1},
        ]

        with self.assertRaisesRegex(ValueError, "conflicting events"):
            summarize_orders(events)

    def test_invalid_item_quantity_is_rejected(self) -> None:
        events = [
            {
                "order_id": "A",
                "event_id": "e1",
                "type": "ITEM_ADDED",
                "sku": "P1",
                "qty": 0,
                "timestamp": 1,
            }
        ]

        with self.assertRaisesRegex(ValueError, "positive integer"):
            summarize_orders(events)


if __name__ == "__main__":
    unittest.main()

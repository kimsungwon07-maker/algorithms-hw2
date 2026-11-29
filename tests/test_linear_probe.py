import unittest

from src.hash_table import HashTable
from src.linear_probe import LinearProbeHashTable
from src.shortener import Shortener


class LinearProbeHashTableTests(unittest.TestCase):
    def test_insert_and_lookup(self):
        table = LinearProbeHashTable()

        table.put("alpha", 1)

        self.assertEqual(table.get("alpha"), 1)
        self.assertEqual(len(table), 1)

    def test_duplicate_key_updates_value_without_increasing_size(self):
        table = LinearProbeHashTable()
        table.put("same", "before")
        table.put("same", "after")

        self.assertEqual(table.get("same"), "after")
        self.assertEqual(len(table), 1)

    def test_collisions_are_resolved_by_linear_probing(self):
        table = LinearProbeHashTable(initial_capacity=8, max_load=None)
        table.put("a", "first")
        table.put("i", "second")
        table.put("q", "third")

        self.assertEqual(table.get("a"), "first")
        self.assertEqual(table.get("i"), "second")
        self.assertEqual(table.get("q"), "third")
        self.assertEqual(table.probe_trace("q"), (1, 2, 3))

    def test_probe_wraps_from_last_slot_to_zero(self):
        table = LinearProbeHashTable(initial_capacity=8, max_load=None)
        table.put("g", "slot-seven")
        table.put("o", "slot-zero")
        table.put("w", "slot-one")

        self.assertEqual(table.get("g"), "slot-seven")
        self.assertEqual(table.get("o"), "slot-zero")
        self.assertEqual(table.get("w"), "slot-one")
        self.assertEqual(table.probe_trace("w"), (7, 0, 1))

    def test_inserting_new_key_into_full_table_raises_overflow(self):
        table = LinearProbeHashTable(initial_capacity=3, max_load=None)
        table.put("", "zero")
        table.put("a", "one")
        table.put("b", "two")

        with self.assertRaises(OverflowError):
            table.put("c", "new")

        self.assertEqual(len(table), 3)
        self.assertEqual(table.get(""), "zero")
        self.assertEqual(table.get("a"), "one")
        self.assertEqual(table.get("b"), "two")

    def test_existing_key_can_be_updated_when_table_is_full(self):
        table = LinearProbeHashTable(initial_capacity=3, max_load=None)
        table.put("", "old-zero")
        table.put("a", "one")
        table.put("b", "two")

        table.put("", "new-zero")

        self.assertEqual(table.get(""), "new-zero")
        self.assertEqual(len(table), 3)

    def test_missing_key_in_full_table_checks_every_slot(self):
        table = LinearProbeHashTable(initial_capacity=3, max_load=None)
        table.put("", "zero")
        table.put("a", "one")
        table.put("b", "two")

        with self.assertRaises(KeyError):
            table.get("c")

        self.assertEqual(table.last_comparisons, 3)

    def test_missing_key_in_empty_table_checks_one_empty_slot(self):
        table = LinearProbeHashTable(initial_capacity=5, max_load=None)

        with self.assertRaises(KeyError):
            table.get("missing")

        self.assertEqual(len(table), 0)
        self.assertEqual(table.last_comparisons, 1)

    def test_probe_comparison_count_resets_on_each_lookup(self):
        table = LinearProbeHashTable(initial_capacity=8, max_load=None)
        table.put("a", 1)
        table.put("i", 2)

        self.assertEqual(table.last_comparisons, 0)
        self.assertEqual(table.get("i"), 2)
        self.assertEqual(table.last_comparisons, 2)

        with self.assertRaises(KeyError):
            table.get("b")
        self.assertEqual(table.last_comparisons, 2)

    def test_resize_rehashes_all_entries(self):
        table = LinearProbeHashTable(initial_capacity=4, max_load=0.5)
        table.put("a", 1)
        table.put("b", 2)
        self.assertEqual(table.capacity, 4)

        table.put("c", 3)

        self.assertEqual(table.capacity, 8)
        self.assertEqual(len(table), 3)
        self.assertEqual(table.get("a"), 1)
        self.assertEqual(table.get("b"), 2)
        self.assertEqual(table.get("c"), 3)

    def test_none_max_load_disables_resize_and_full_insert_fails(self):
        table = LinearProbeHashTable(initial_capacity=2, max_load=None)
        table.put("a", 1)
        table.put("b", 2)

        self.assertEqual(table.capacity, 2)
        self.assertEqual(table.load_factor, 1.0)
        with self.assertRaises(OverflowError):
            table.put("c", 3)
        self.assertEqual(table.capacity, 2)

    def test_constructor_validates_capacity_and_max_load(self):
        for capacity in (0, -1):
            with self.subTest(capacity=capacity):
                with self.assertRaises(ValueError):
                    LinearProbeHashTable(initial_capacity=capacity)
        for capacity in (True, 1.5, "8"):
            with self.subTest(capacity=capacity):
                with self.assertRaises(TypeError):
                    LinearProbeHashTable(initial_capacity=capacity)

        for max_load in (0, -0.1, 1, 1.1):
            with self.subTest(max_load=max_load):
                with self.assertRaises(ValueError):
                    LinearProbeHashTable(max_load=max_load)
        for max_load in (True, "0.75"):
            with self.subTest(max_load=max_load):
                with self.assertRaises(TypeError):
                    LinearProbeHashTable(max_load=max_load)

    def test_key_and_trace_methods_validate_string_keys(self):
        table = LinearProbeHashTable()

        with self.assertRaises(TypeError):
            table.put(1, "value")
        with self.assertRaises(TypeError):
            table.get(1)
        with self.assertRaises(TypeError):
            table.hash_trace(1)
        with self.assertRaises(TypeError):
            table.probe_trace(1)
        self.assertEqual(table.last_comparisons, 0)

    def test_hash_trace_probe_trace_and_bucket_iteration(self):
        table = LinearProbeHashTable(initial_capacity=8, max_load=None)
        table.put("a", "first")
        table.put("i", "second")

        self.assertEqual(table.hash_trace("ab"), (1, 1))
        self.assertEqual(table.probe_trace("i"), (1, 2))
        self.assertEqual(
            list(table.iter_buckets()),
            [
                (0, ()),
                (1, (("a", "first"),)),
                (2, (("i", "second"),)),
                (3, ()),
                (4, ()),
                (5, ()),
                (6, ()),
                (7, ()),
            ],
        )

    def test_shortener_works_with_chaining_and_linear_probe_tables(self):
        for table_class in (HashTable, LinearProbeHashTable):
            with self.subTest(table_class=table_class.__name__):
                shortener = Shortener(table_class=table_class)
                first_url = "https://example.test/first"
                second_url = "https://example.test/second"

                first_code = shortener.shorten(first_url)
                self.assertEqual(shortener.shorten(first_url), first_code)
                second_code = shortener.shorten(second_url)

                self.assertNotEqual(first_code, second_code)
                self.assertEqual(shortener.expand(first_code), first_url)
                self.assertEqual(shortener.expand(second_code), second_url)
                with self.assertRaises(KeyError):
                    shortener.expand("missing")


if __name__ == "__main__":
    unittest.main()
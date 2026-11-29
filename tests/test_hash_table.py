import unittest

from src.hash_table import HashTable


class HashTableTests(unittest.TestCase):
    def test_empty_lookup_raises_key_error_without_comparisons(self):
        table = HashTable()

        with self.assertRaises(KeyError):
            table.get("missing")

        self.assertEqual(table.last_comparisons, 0)
        self.assertEqual(len(table), 0)

    def test_put_and_get_and_update_existing_key(self):
        table = HashTable()

        table.put("key", "first")
        self.assertEqual(table.get("key"), "first")

        table.put("key", "updated")
        self.assertEqual(table.get("key"), "updated")
        self.assertEqual(len(table), 1)

    def test_colliding_keys_are_retained_and_failed_search_counts_nodes(self):
        table = HashTable(initial_capacity=8, max_load=None)
        # With one-character keys, a/i/q/y share a Horner bucket at capacity 8.
        table.put("a", 1)
        table.put("i", 2)
        table.put("q", 3)

        self.assertEqual(table.get("a"), 1)
        self.assertEqual(table.get("i"), 2)
        self.assertEqual(table.get("q"), 3)
        with self.assertRaises(KeyError):
            table.get("y")
        self.assertEqual(table.last_comparisons, 3)

    def test_empty_bucket_miss_has_zero_comparisons(self):
        table = HashTable(initial_capacity=8, max_load=None)
        table.put("a", 1)

        with self.assertRaises(KeyError):
            table.get("b")

        self.assertEqual(table.last_comparisons, 0)

    def test_successful_search_counts_compared_nodes(self):
        table = HashTable(initial_capacity=8, max_load=None)
        table.put("key", "value")

        self.assertEqual(table.get("key"), "value")
        self.assertEqual(table.last_comparisons, 1)

    def test_resize_happens_only_after_load_exceeds_limit(self):
        table = HashTable(initial_capacity=4, max_load=0.5)
        table.put("one", 1)
        table.put("two", 2)
        self.assertEqual(table.capacity, 4)
        self.assertEqual(table.load_factor, 0.5)

        table.put("three", 3)

        self.assertEqual(table.capacity, 8)
        self.assertEqual(len(table), 3)
        self.assertEqual(table.get("one"), 1)
        self.assertEqual(table.get("two"), 2)
        self.assertEqual(table.get("three"), 3)

    def test_none_max_load_disables_automatic_resize(self):
        table = HashTable(initial_capacity=2, max_load=None)
        for key in ("one", "two", "three", "four"):
            table.put(key, key)

        self.assertEqual(table.capacity, 2)
        self.assertEqual(len(table), 4)
        self.assertEqual(table.load_factor, 2.0)

    def test_lookup_comparison_count_is_per_request(self):
        table = HashTable(initial_capacity=8, max_load=None)
        for key in ("a", "i", "q"):
            table.put(key, key)

        with self.assertRaises(KeyError):
            table.get("y")
        self.assertEqual(table.last_comparisons, 3)

        with self.assertRaises(KeyError):
            table.get("b")
        self.assertEqual(table.last_comparisons, 0)


if __name__ == "__main__":
    unittest.main()

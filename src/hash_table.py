"""A string-keyed hash table using separate chaining."""

from collections.abc import Iterator
from typing import Generic, TypeVar

_Value = TypeVar("_Value")


class _Node(Generic[_Value]):
    __slots__ = ("key", "value", "next")

    def __init__(
        self, key: str, value: _Value, next_node: "_Node[_Value] | None" = None
    ) -> None:
        self.key = key
        self.value = value
        self.next = next_node


class HashTable(Generic[_Value]):
    def __init__(
        self, initial_capacity: int = 8, max_load: float | None = 0.75
    ) -> None:
        if isinstance(initial_capacity, bool) or not isinstance(initial_capacity, int):
            raise TypeError("initial_capacity must be an integer")
        if initial_capacity <= 0:
            raise ValueError("initial_capacity must be positive")
        if max_load is not None:
            if isinstance(max_load, bool) or not isinstance(max_load, (int, float)):
                raise TypeError("max_load must be a number or None")
            if max_load <= 0:
                raise ValueError("max_load must be positive")

        self._buckets: list[_Node[_Value] | None] = [None] * initial_capacity
        self._size = 0
        self._max_load = max_load
        self.last_comparisons = 0

    @property
    def capacity(self) -> int:
        return len(self._buckets)

    @property
    def load_factor(self) -> float:
        return self._size / self.capacity

    def __len__(self) -> int:
        return self._size

    @staticmethod
    def _hash_steps(key: str, capacity: int) -> Iterator[int]:
        value = 0
        for character in key:
            value = (31 * value + ord(character)) % capacity
            yield value

    @classmethod
    def _bucket_index(cls, key: str, capacity: int) -> int:
        value = 0
        for value in cls._hash_steps(key, capacity):
            pass
        return value

    def hash_trace(self, key: str) -> tuple[int, ...]:
        if not isinstance(key, str):
            raise TypeError("key must be a string")
        return tuple(self._hash_steps(key, self.capacity))

    def iter_buckets(self) -> Iterator[tuple[int, tuple[tuple[str, _Value], ...]]]:
        for index, bucket in enumerate(self._buckets):
            entries = []
            node = bucket
            while node is not None:
                entries.append((node.key, node.value))
                node = node.next
            yield index, tuple(entries)

    def put(self, key: str, value: _Value) -> None:
        if not isinstance(key, str):
            raise TypeError("key must be a string")

        index = self._bucket_index(key, self.capacity)
        node = self._buckets[index]
        while node is not None:
            if node.key == key:
                node.value = value
                return
            node = node.next

        self._buckets[index] = _Node(key, value, self._buckets[index])
        self._size += 1
        if self._max_load is not None and self.load_factor > self._max_load:
            self._resize()

    def get(self, key: str) -> _Value:
        if not isinstance(key, str):
            self.last_comparisons = 0
            raise TypeError("key must be a string")

        self.last_comparisons = 0
        index = self._bucket_index(key, self.capacity)
        node = self._buckets[index]
        while node is not None:
            self.last_comparisons += 1
            if node.key == key:
                return node.value
            node = node.next
        raise KeyError(key)

    def _resize(self) -> None:
        old_buckets = self._buckets
        new_capacity = self.capacity * 2
        self._buckets = [None] * new_capacity

        for bucket in old_buckets:
            node = bucket
            while node is not None:
                next_node = node.next
                index = self._bucket_index(node.key, new_capacity)
                node.next = self._buckets[index]
                self._buckets[index] = node
                node = next_node

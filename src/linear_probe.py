class LinearProbeHashTable:

    def __init__(self, initial_capacity=8, max_load=0.75):
        if isinstance(initial_capacity, bool) or not isinstance(initial_capacity, int):
            raise TypeError("initial_capacity must be an integer")
        if initial_capacity <= 0:
            raise ValueError("initial_capacity must be positive")

        if max_load is not None:
            if isinstance(max_load, bool) or not isinstance(max_load, (int, float)):
                raise TypeError("max_load must be a number or None")
            if not 0 < max_load < 1:
                raise ValueError("max_load must be between 0 and 1")

        self._slots = [None] * initial_capacity
        self._size = 0
        self._max_load = max_load
        self.last_comparisons = 0

    @property
    def capacity(self):
        return len(self._slots)

    @property
    def load_factor(self):
        return self._size / self.capacity

    def __len__(self):
        return self._size

    @staticmethod
    def _bucket_index(key, capacity):
        h = 0

        for character in key:
            h = (31 * h + ord(character)) % capacity

        return h

    def _put_slot(self, key, value):
        cap = self.capacity
        start = self._bucket_index(key, cap)

        for offset in range(cap):
            idx = (start + offset) % cap
            slot = self._slots[idx]

            if slot is None:
                self._slots[idx] = (key, value)
                self._size += 1
                return True

            if slot[0] == key:
                self._slots[idx] = (key, value)
                return False

        raise OverflowError("Hash table is full")

    def put(self, key, value):
        if not isinstance(key, str):
            raise TypeError("key must be a string")

        inserted = self._put_slot(key, value)
        if inserted and self._max_load is not None and self.load_factor > self._max_load:
            self._resize()

    def get(self, key):
        self.last_comparisons = 0
        if not isinstance(key, str):
            raise TypeError("key must be a string")

        cap = self.capacity
        start = self._bucket_index(key, cap)

        for offset in range(cap):
            idx = (start + offset) % cap
            slot = self._slots[idx]
            self.last_comparisons += 1

            if slot is None:
                raise KeyError(key)

            if slot[0] == key:
                return slot[1]

        raise KeyError(key)

    def _resize(self):
        old_slots = self._slots
        self._slots = [None] * (self.capacity * 2)
        self._size = 0

        for item in old_slots:
            if item is not None:
                self._put_slot(item[0], item[1])

    def hash_trace(self, key):
        if not isinstance(key, str):
            raise TypeError("key must be a string")

        steps = []
        h = 0
        cap = self.capacity

        for character in key:
            h = (31 * h + ord(character)) % cap
            steps.append(h)

        return tuple(steps)

    def probe_trace(self, key):
        if not isinstance(key, str):
            raise TypeError("key must be a string")

        cap = self.capacity
        start = self._bucket_index(key, cap)
        path = []

        for offset in range(cap):
            idx = (start + offset) % cap
            slot = self._slots[idx]
            path.append(idx)

            if slot is None or slot[0] == key:
                break

        return tuple(path)

    def iter_buckets(self):
        for idx, slot in enumerate(self._slots):
            if slot is None:
                yield idx, ()
            else:
                yield idx, (slot,)

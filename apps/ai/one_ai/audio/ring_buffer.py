import threading

import numpy as np

class AudioRingBuffer:
    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("A kapacitas pozitiv egesz szam kell legyen.")

        self._capacity = capacity
        self._buffer = np.zeros(capacity, dtype = np.int16)
        self._write_index = 0
        self._filled = 0
        self._lock = threading.Lock()

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def filled(self) -> int:
        with self._lock:
            return self._filled

    def extend(self, chunk: np.ndarray) -> None:
        size = chunk.size

        if size == 0:
            return
        
        if size >= self._capacity:
            chunk = chunk[-self.capacity:]
            size = chunk.size

        with self._lock:
            end = self._write_index + size

            if end <= self._capacity:
                self._buffer[self._write_index:end] = chunk
            else:
                first_part = self._capacity - self._write_index
                self._buffer[self._write_index:] = chunk[:first_part]
                self._buffer[:end % self._capacity] = chunk[first_part:]

            self._write_index = end % self._capacity
            self._filled = min(self._capacity, self._filled + size)

    def get_recent(self, sample_count: int) -> np.ndarray:
        with self._lock:
            count = min(sample_count, self._filled)
            if count <= 0:
                return np.zeros(0, dtype = np.int16)

            start = (self._write_index - count) % self._capacity
            if start + count <= self._capacity:
                return self._buffer[start:start + count].copy()

            first_part = self._capacity - start
            return np.concatenate((self._buffer[start:], self._buffer[:count - first_part]))

    def clear(self) -> None:
        with self._lock:
            self._write_index = 0
            self._filled = 0
import numpy as np
import pytest

from one_ai.audio.ring_buffer import AudioRingBuffer

def test_rejects_non_positive_capacity():
    with pytest.raises(ValueError):
        AudioRingBuffer(0)

def test_returns_only_what_is_filled():
    buffer = AudioRingBuffer(10)
    buffer.extend(np.arange(4, dtype = np.int16))

    assert buffer.filled == 4
    np.testing.assert_array_equal(buffer.get_recent(10), np.arange(4, dtype = np.int16))

def test_wraps_around_and_keeps_order():
    buffer = AudioRingBuffer(5)
    buffer.extend(np.arange(4, dtype = np.int16))
    buffer.extend(np.arange(4, 8, dtype = np.int16))

    assert buffer.filled == 5

    np.testing.assert_array_equal(buffer.get_recent(5), np.arange(3, 8, dtype = np.int16))

def test_chunk_larger_than_capacity_keeps_tail():
    buffer = AudioRingBuffer(3)
    buffer.extend(np.arange(10, dtype = np.int16))

    np.testing.assert_array_equal(buffer.get_recent(3), np.array([7, 8, 9], dtype = np.int16))

def test_clear_empties_buffer():
    buffer = AudioRingBuffer(5)
    buffer.extend(np.arange(5, dtype = np.int16))
    buffer.clear()

    assert buffer.filled == 0
    assert buffer.get_recent(5).size == 0

def test_get_recent_returns_copy():
    buffer = AudioRingBuffer(5)
    buffer.extend(np.arange(5, dtype = np.int16))

    snapshot = buffer.get_recent(5)
    buffer.extend(np.arange(5, dtype = np.int16))

    np.testing.assert_array_equal(snapshot, np.arange(5, dtype = np.int16))
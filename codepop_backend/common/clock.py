"""Hybrid logical clock (HLC) used for the `version` sync field.

LLD Conventions: "Changes are applied in order of `version`. Two nodes can
produce the same `version`, so ties are broken by comparing `originNodeId`."

A version packs wall-clock milliseconds in the high bits and a 16-bit counter in
the low bits. It never goes backwards on this node, even if the system clock
does, and `observe()` lets a node move its clock past a version it received from
a peer (used by the Sprint 2 sync engine).
"""

import threading
import time

_COUNTER_BITS = 16
_COUNTER_MASK = (1 << _COUNTER_BITS) - 1


class HybridLogicalClock:
    def __init__(self, wall_clock_ms=None):
        self._wall_clock_ms = wall_clock_ms or (lambda: int(time.time() * 1000))
        self._last = 0
        self._lock = threading.Lock()

    def now(self) -> int:
        """Return a new version, strictly greater than every earlier one."""
        with self._lock:
            physical = self._wall_clock_ms() << _COUNTER_BITS
            self._last = max(physical, self._last + 1)
            return self._last

    def observe(self, remote_version: int) -> None:
        """Advance past a version received from another node."""
        with self._lock:
            self._last = max(self._last, remote_version)

    @staticmethod
    def physical_ms(version: int) -> int:
        return version >> _COUNTER_BITS


clock = HybridLogicalClock()

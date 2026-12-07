import json
from collections.abc import Mapping
from json import JSONDecodeError
from types import MappingProxyType


class VectorClock:
    """
    A vector clock is a data structure used for determining the partial
    ordering of events in a distributed system and detecting causality
    violations.

    See https://en.wikipedia.org/wiki/Vector_clock.

    This implements a vector where each process has its own clock.

    A typical description will have the counter start from 1 and increment by
    1 every time there is a change.

    However, this implementation allows the counter increase by whatever the
    client asks for.  Our processes can set the counter to their own clock,
    hence allow us to resolve conflicts (unordered changes) by leaning towards
    later (more recent) object versions.

    A clock is immutable and hashable, so that it can be a set member or dict
    key.  Every count is at least 1: a process with no events is left out, so
    that each clock has exactly one spelling.
    """

    def __init__(self, counts: Mapping[str, int]) -> None:
        """counts maps each process to its count."""
        for clock, value in counts.items():
            # bool is a subclass of int, but True is not a count
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError(f"Count for {clock!r} must be an int, not {value!r}")
            if value < 1:
                raise ValueError(f"Count for {clock!r} must be at least 1, not {value}")
        self.clocks: Mapping[str, int] = MappingProxyType(dict(counts))

    def with_clock(self, clock: str, value: int) -> "VectorClock":
        """A copy of this clock with one process's count moved forward."""
        old = self.clocks.get(clock)
        if old is not None and value < old:
            raise ValueError(f"Can't go backwards from {old} to {value}")
        return VectorClock({**self.clocks, clock: value})

    def get_clock(self, clock: str, default: int | None = None) -> int | None:
        return self.clocks.get(clock, default)

    def compare(self, other: "VectorClock", tiebreak: bool) -> int:
        """Compare two clocks.

        :param other:  Vector clock to compare to.
        :param tiebreak:  If True, tiebreak two clocks that are not otherwise ordered
                          in the traditional sense of a vector clock.
        :return: -1 if self < other, 1 if self > other, 0 otherwise.
                 If tiebreak is False, 0 does not mean they are equal,
                 it means they are not ordered.
                 If tiebreak is True, 0 means they are equal.
        """
        all_keys = self.clocks.keys() | other.clocks.keys()

        # if there are keys, and every element in the vector is ==, then ==
        comp = len(all_keys) > 0
        for key in all_keys:
            if not self.clocks.get(key, 0) == other.clocks.get(key, 0):
                comp = False
                break
        if comp:
            return 0

        # if there are keys, and every element in the vector is <=, and at
        # least one is <, then <
        all_le = True
        some_lt = False
        for key in all_keys:
            val = self.clocks.get(key, 0)
            other_val = other.clocks.get(key, 0)
            if not val <= other_val:
                all_le = False
                break
            if val < other_val:
                some_lt = True
        if all_le and some_lt:
            return -1

        # if there are keys, and every element in the vector is >=, and at
        # least one is >, then >
        all_ge = True
        some_gt = False
        for key in all_keys:
            val = self.clocks.get(key, 0)
            other_val = other.clocks.get(key, 0)
            if not val >= other_val:
                all_ge = False
                break
            if val > other_val:
                some_gt = True
        if all_ge and some_gt:
            return 1

        if tiebreak:
            # If it's not <, >, or ==, then we tiebreak
            return self._compare_tiebreak(other)

        return 0

    def _compare_tiebreak(self, other: "VectorClock") -> int:
        """Tiebreak two clocks even if they are not ordered."""

        # First, tiebreak by picking the highest clock value (to try to lean
        # towards more recency).  A process missing from a clock counts as 0,
        # so an empty clock's max is 0.
        max_clock1 = max(self.clocks.values(), default=0)
        max_clock2 = max(other.clocks.values(), default=0)
        if max_clock1 < max_clock2:
            return -1
        if max_clock1 > max_clock2:
            return 1

        # Still tied.  Tiebreak by json dict.
        sc_str = str(self)
        oc_str = str(other)
        if sc_str < oc_str:
            return -1
        if sc_str > oc_str:
            return 1
        return 0

    # Equality is ambiguous: does it mean "the same" or simply "unordered"?
    # We are going to implement it to mean "the same".
    # So, unordered is not <, >, or ==.
    # We will implement == and !=, but not <= or >=, as that is confusing.

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, VectorClock):
            return NotImplemented
        return self.compare(other, True) == 0

    def __hash__(self) -> int:
        return hash(frozenset(self.clocks.items()))

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, VectorClock):
            return NotImplemented
        return self.compare(other, False) < 0

    # def __le__(self, other: "VectorClock") -> bool:
    #     return self.compare(other) != 1

    def __gt__(self, other: object) -> bool:
        if not isinstance(other, VectorClock):
            return NotImplemented
        return self.compare(other, False) > 0

    # def __ge__(self, other: "VectorClock") -> bool:
    #     return self.compare(other) != -1

    def __str__(self) -> str:
        return json.dumps(
            dict(self.clocks),
            # Sorting is not needed, but let's be easy on the eyes
            sort_keys=True,
            # No whitespace: https://stackoverflow.com/a/16311587
            separators=(",", ":"),
        )

    def __repr__(self) -> str:
        return f"VectorClock({dict(self.clocks)})"

    @staticmethod
    def from_string(string: str) -> "VectorClock":
        try:
            return VectorClock(json.loads(string))
        except JSONDecodeError as err:
            raise ValueError from err

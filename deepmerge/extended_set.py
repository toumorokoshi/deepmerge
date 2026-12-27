from typing import Sequence, Any, Dict, List, Optional, Set


def _is_or_equal(candidate: Any, existing: Any) -> bool:
    """Treat identity or equality in either direction as an existing match.

    Custom objects may define asymmetric equality. Preserve the stored value
    whenever either operand considers the other equal, independent of order.
    Identity still avoids invoking equality for the same object (e.g. NaN).
    """
    return candidate is existing or existing == candidate or candidate == existing


class ExtendedSet(set):
    """
    A membership index for hashable and unhashable values.

    Built-in containers are indexed by equality-compatible structural hashes.
    Custom objects and recursive containers use equality scans instead, since
    their equality cannot safely be inferred from their representation.
    Values must not change while they are in the index.
    """

    def __init__(self, elements: Sequence) -> None:
        self._buckets: Dict[int, List[Any]] = {}
        self._fallback: List[Any] = []
        self._elements: List[Any] = []
        for element in elements:
            self._insert(element)

    def _insert(self, element: Any) -> None:
        key = self._hash_element(element)
        candidates = self._candidates(key)
        if not any(_is_or_equal(element, existing) for existing in candidates):
            if key is None:
                self._fallback.append(element)
            else:
                self._buckets.setdefault(key, []).append(element)
            self._elements.append(element)

    def _hash_element(self, element: Any) -> Optional[int]:
        return self._structural_hash(element, set())

    def _structural_hash(self, element: Any, active: Set[int]) -> Optional[int]:
        # Exact types only: subclasses can define different equality rules.
        kind = type(element)
        if kind in (type(None), bool, int, float, complex, str, bytes):
            return hash(element)
        if kind is bytearray:
            return hash(bytes(element))
        if kind not in (dict, list, tuple, set, frozenset):
            return None
        identity = id(element)
        if identity in active:
            return None
        active.add(identity)
        try:
            if kind is dict:
                pairs = []
                for key, value in element.items():
                    key_hash = self._structural_hash(key, active)
                    value_hash = self._structural_hash(value, active)
                    if key_hash is None or value_hash is None:
                        return None
                    pairs.append((key_hash, value_hash))
                return hash(("dict", frozenset(pairs)))
            hashes = []
            for value in element:
                value_hash = self._structural_hash(value, active)
                if value_hash is None:
                    return None
                hashes.append(value_hash)
            if kind in (set, frozenset):
                return hash(("set", frozenset(hashes)))
            return hash((kind, tuple(hashes)))
        finally:
            active.remove(identity)

    def _candidates(self, key: Optional[int]) -> List[Any]:
        if key is None:
            return self._elements
        return self._buckets.get(key, []) + self._fallback

    def __contains__(self, obj: Any) -> bool:
        return any(
            _is_or_equal(obj, existing) for existing in self._candidates(self._hash_element(obj))
        )

    def __iter__(self) -> Any:
        yield from self._elements

    def __len__(self) -> int:
        return len(self._elements)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, ExtendedSet):
            return len(self) == len(other) and all(x in other for x in self)
        if isinstance(other, (set, frozenset)):
            # A real set can only contain hashable values, so an
            # ExtendedSet holding unhashable values can never equal one.
            # Note: set(...) cannot take self directly, as the constructor
            # copies the underlying set storage instead of iterating self.
            try:
                return set(list(self)) == other
            except TypeError:
                return False
        return NotImplemented

    def __ne__(self, other: object) -> bool:
        result = self.__eq__(other)
        if result is NotImplemented:
            return result
        return not result

    # The inherited set operations below would otherwise operate on the
    # (never-initialized) underlying set storage and silently lose every
    # element, so they are implemented against ``_elements`` instead.
    # Results are ExtendedSets so unhashable elements survive.

    @staticmethod
    def _in(element: Any, other: Any) -> bool:
        if isinstance(other, ExtendedSet):
            return element in other
        try:
            return element in other
        except TypeError:
            return any(_is_or_equal(element, existing) for existing in other)

    def copy(self) -> "ExtendedSet":
        return ExtendedSet(self._elements)

    def union(self, *others: Any) -> "ExtendedSet":
        result = self.copy()
        for other in others:
            for element in other:
                result._insert(element)
        return result

    def intersection(self, *others: Any) -> "ExtendedSet":
        materialized = [list(other) for other in others]
        return ExtendedSet(
            [
                element
                for element in self._elements
                if all(self._in(element, other) for other in materialized)
            ]
        )

    def difference(self, *others: Any) -> "ExtendedSet":
        materialized = [list(other) for other in others]
        return ExtendedSet(
            [
                element
                for element in self._elements
                if not any(self._in(element, other) for other in materialized)
            ]
        )

    def symmetric_difference(self, other: Any) -> "ExtendedSet":
        other = list(other)
        result = self.difference(other)
        for element in other:
            if element not in self:
                result._insert(element)
        return result

    def issubset(self, other: Any) -> bool:
        other = list(other)
        return all(self._in(element, other) for element in self._elements)

    def issuperset(self, other: Any) -> bool:
        return all(element in self for element in other)

    def isdisjoint(self, other: Any) -> bool:
        return not any(element in self for element in other)

    def add(self, element: Any) -> None:
        self._insert(element)

    def _rebuild(self, elements: List[Any]) -> None:
        self._buckets = {}
        self._fallback = []
        self._elements = []
        for element in elements:
            self._insert(element)

    def discard(self, element: Any) -> None:
        self._rebuild([e for e in self._elements if not _is_or_equal(element, e)])

    def remove(self, element: Any) -> None:
        if element not in self:
            raise KeyError(element)
        self.discard(element)

    def pop(self) -> Any:
        if not self._elements:
            raise KeyError("pop from an empty set")
        element = self._elements[0]
        self.discard(element)
        return element

    def clear(self) -> None:
        self._rebuild([])

    def update(self, *others: Any) -> None:
        for other in others:
            for element in other:
                self._insert(element)

    def intersection_update(self, *others: Any) -> None:
        self._rebuild(list(self.intersection(*others)))

    def difference_update(self, *others: Any) -> None:
        self._rebuild(list(self.difference(*others)))

    def symmetric_difference_update(self, other: Any) -> None:
        self._rebuild(list(self.symmetric_difference(other)))

    def __or__(self, other: Any) -> Any:
        if not isinstance(other, (set, frozenset)):
            return NotImplemented
        return self.union(other)

    __ror__ = __or__

    def __and__(self, other: Any) -> Any:
        if not isinstance(other, (set, frozenset)):
            return NotImplemented
        return self.intersection(other)

    __rand__ = __and__

    def __sub__(self, other: Any) -> Any:
        if not isinstance(other, (set, frozenset)):
            return NotImplemented
        return self.difference(other)

    def __rsub__(self, other: Any) -> Any:
        if not isinstance(other, (set, frozenset)):
            return NotImplemented
        return ExtendedSet(list(other)).difference(self)

    def __xor__(self, other: Any) -> Any:
        if not isinstance(other, (set, frozenset)):
            return NotImplemented
        return self.symmetric_difference(other)

    __rxor__ = __xor__

    def __le__(self, other: Any) -> Any:
        if not isinstance(other, (set, frozenset)):
            return NotImplemented
        return self.issubset(other)

    def __lt__(self, other: Any) -> Any:
        if not isinstance(other, (set, frozenset)):
            return NotImplemented
        return len(self) < len(other) and self.issubset(other)

    def __ge__(self, other: Any) -> Any:
        if not isinstance(other, (set, frozenset)):
            return NotImplemented
        return self.issuperset(other)

    def __gt__(self, other: Any) -> Any:
        if not isinstance(other, (set, frozenset)):
            return NotImplemented
        return len(self) > len(other) and self.issuperset(other)

    def __repr__(self) -> str:
        return f"{type(self).__name__}({list(self)!r})"

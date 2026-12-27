from __future__ import annotations

from typing import Any, Sequence, TypeVar

from . import strategy as s

_T = TypeVar("_T")


class Merger:
    """
    Merges objects based on provided strategies

    :param type_strategies, List[Tuple]: a list of (Type, Strategy) pairs
           that should be used against incoming types. For example: (dict, "override").
    """

    PROVIDED_TYPE_STRATEGIES: dict[type, type[s.StrategyList]] = {
        list: s.ListStrategies,
        dict: s.DictStrategies,
        set: s.SetStrategies,
        frozenset: s.SetStrategies,
    }

    def __init__(
        self,
        type_strategies: Sequence[tuple[type, s.StrategyCallable | s.StrategyListInitable]],
        fallback_strategies: s.StrategyListInitable,
        type_conflict_strategies: s.StrategyListInitable,
    ) -> None:
        self._fallback_strategy = s.FallbackStrategies(fallback_strategies)
        self._type_conflict_strategy = s.TypeConflictStrategies(type_conflict_strategies)

        self._type_strategies: list[tuple[type, s.StrategyCallable]] = []
        for typ, strategy in type_strategies:
            strategy_list = self._provided_strategy_list(typ)
            if strategy_list is not None:
                # Customise a StrategyList instance for this type
                self._type_strategies.append((typ, strategy_list(strategy)))
            elif callable(strategy):
                self._type_strategies.append((typ, strategy))
            else:
                raise ValueError(f"Cannot handle ({typ}, {strategy})")
        return

    @classmethod
    def _provided_strategy_list(cls, typ: Any) -> type[s.StrategyList] | None:
        # Built-in strategy names also apply to subclasses of the provided
        # types (e.g. OrderedDict, defaultdict), so a subclass can be given
        # a different strategy from its parent type. ``typ`` is not always
        # a class: a tuple of types is valid with a callable strategy.
        if not isinstance(typ, type):
            return None
        for provided_type, strategy_list in cls.PROVIDED_TYPE_STRATEGIES.items():
            if typ is provided_type or issubclass(typ, provided_type):
                return strategy_list
        return None

    def merge(self, base: _T, nxt: _T) -> _T:
        return self.value_strategy([], base, nxt)

    def type_conflict_strategy(self, path: list, base: Any, nxt: Any) -> Any:
        return self._type_conflict_strategy(self, path, base, nxt)

    def value_strategy(self, path: list, base: _T, nxt: _T) -> _T:
        # Check for strategy based on type of base, next
        for typ, strategy in self._type_strategies:
            if isinstance(base, typ) and isinstance(nxt, typ):
                # We have a strategy for this type
                return strategy(self, path, base, nxt)

        # set and frozenset are not subclasses of each other, but a set
        # strategy (union/intersect/override) applies to a mixed pair just
        # as it does to two sets or two frozensets. Without this, merging
        # {1} with frozenset({2}) fell through to the type-conflict
        # strategy and silently dropped the base elements.
        if isinstance(base, (set, frozenset)) and isinstance(nxt, (set, frozenset)):
            for typ, strategy in self._type_strategies:
                if typ in (set, frozenset):
                    return strategy(self, path, base, nxt)

        if isinstance(base, type(nxt)) or isinstance(nxt, type(base)):
            # no known strategy but base, next are similar types
            return self._fallback_strategy(self, path, base, nxt)

        # No known strategy and base, next are different types.
        return self.type_conflict_strategy(path, base, nxt)

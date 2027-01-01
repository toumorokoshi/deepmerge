from __future__ import annotations

import sys
from copy import copy
from typing import Callable, Any

if sys.version_info >= (3, 10):
    from typing import TypeAlias
else:
    from typing_extensions import TypeAlias

import deepmerge.merger
from ..exception import StrategyNotFound, InvalidMerge

STRATEGY_END = object()


def preserve_base_type(base: Any, result: Any) -> Any:
    """
    Return ``result`` as an instance of ``type(base)`` when ``base`` is a
    subclass of the plain container type (e.g. a ``list`` or ``set``
    subclass registered with its own strategy).

    Without this, ``base + nxt`` / ``base | nxt`` downgrade the merged
    value to a plain ``list``/``set``, so a later merge no longer matches
    the subclass strategy and silently falls through to the plain type's
    strategy instead.

    The subclass instance is made by copying ``base`` and replacing its
    contents, rather than calling ``type(base)(result)``: a subclass
    ``__init__`` may take other arguments (or interpret a single argument
    differently), and copying also keeps any extra attributes ``base``
    carries. If copying or replacing the contents fails, the plain
    result is returned unchanged, matching the previous behaviour.
    """
    if type(base) is type(result):
        return result
    try:
        merged = copy(base)
        if isinstance(result, list):
            merged[:] = result
        elif isinstance(result, set):
            merged.clear()
            merged.update(result)
        else:
            return result
    except Exception:
        return result
    return merged


# Note: We use string annotations here to prevent circular import caused by Merger
StrategyCallable: TypeAlias = "Callable[[deepmerge.merger.Merger, list, Any, Any], Any]"
StrategyListInitable: TypeAlias = "str | StrategyCallable | list[str | StrategyCallable]"


class StrategyList:
    NAME: str

    def __init__(self, strategy_list: StrategyListInitable) -> None:
        if not isinstance(strategy_list, list):
            strategy_list = [strategy_list]
        self._strategies: list[StrategyCallable] = [self._expand_strategy(s) for s in strategy_list]

    @classmethod
    def _expand_strategy(cls, strategy: str | StrategyCallable) -> StrategyCallable:
        """
        :param strategy: string or function

        If the strategy is a string, attempt to resolve it
        among the built in strategies.

        Otherwise, return the value, implicitly assuming it's a function.
        """
        if isinstance(strategy, str):
            method_name = f"strategy_{strategy}"
            if hasattr(cls, method_name):
                return getattr(cls, method_name)
            raise StrategyNotFound(strategy)
        return strategy

    def __call__(self, config: deepmerge.merger.Merger, path: list, base: Any, nxt: Any) -> Any:
        for s in self._strategies:
            ret_val = s(config, path, base, nxt)
            if ret_val is not STRATEGY_END:
                return ret_val
        raise InvalidMerge(self.NAME, config, path, base, nxt)
